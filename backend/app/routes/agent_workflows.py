"""Autonomous Agent Command Center, Workflow Runs, SSE stream, and Approval Gates."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents.workflow_engine import (
    create_workflow_run,
    execute_workflow_run,
    launch_workflow_in_background,
    retry_failed_step,
)
from app.database import SessionLocal, get_db
from app.models import AppSetting, AuditLog, RecruitmentDrive, RecruitmentEmail, WorkflowRun, WorkflowStep
from app.models.schemas import AgentApprovalRequest, AgentRejectRequest, AgentRunRequest

router = APIRouter(tags=["AI Agent & Workflows"])


def _serialize_step(st: WorkflowStep) -> dict:
    return {
        "id": st.id,
        "step_order": st.step_order,
        "state_key": st.state_key,
        "label": st.label,
        "tool_name": st.tool_name,
        "status": st.status,
        "idempotency_key": st.idempotency_key,
        "decision_explanation": st.decision_explanation,
        "output_payload": st.output_payload,
        "error_details": st.error_details,
        "retry_count": st.retry_count,
        "duration_ms": st.duration_ms,
        "started_at": st.started_at.isoformat() if st.started_at else None,
        "completed_at": st.completed_at.isoformat() if st.completed_at else None,
    }


def _serialize_run(run: WorkflowRun, db: Session) -> dict:
    steps = (
        db.query(WorkflowStep)
        .filter(WorkflowStep.workflow_run_id == run.id)
        .order_by(WorkflowStep.step_order.asc())
        .all()
    )
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first() if run.drive_id else None
    email = db.query(RecruitmentEmail).filter(RecruitmentEmail.id == run.email_id).first() if run.email_id else None
    return {
        "id": run.id,
        "drive_id": run.drive_id,
        "company_name": drive.company_name if drive else None,
        "job_role": drive.job_role if drive else None,
        "email_id": run.email_id,
        "email_subject": email.subject if email else None,
        "workflow_type": run.workflow_type,
        "execution_mode": run.execution_mode,
        "autopilot_enabled": run.autopilot_enabled,
        "status": run.status,
        "current_step_index": run.current_step_index,
        "current_step_name": run.current_step_name,
        "progress_percentage": run.progress_percentage,
        "action_plan": run.action_plan or [],
        "decision_summary": run.decision_summary,
        "duration_seconds": run.duration_seconds,
        "manual_baseline_minutes": run.manual_baseline_minutes,
        "error_message": run.error_message,
        "report_json": run.report_json,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "steps": [_serialize_step(s) for s in steps],
    }


@router.post("/api/agent/run")
def run_agent(payload: AgentRunRequest, background: bool = False, db: Session = Depends(get_db)):
    email_id = payload.email_id
    drive_id = payload.drive_id

    if payload.is_demo and payload.execution_mode not in {None, "sandbox"}:
        raise HTTPException(400, "Use a real Gmail message for a live run.")
    if payload.is_demo and not email_id and not drive_id:
        # Pick unprocessed sample recruitment email first, or reset sample #1 for clean repeatable live demo
        sample = (
            db.query(RecruitmentEmail)
            .filter(RecruitmentEmail.source == "sample", RecruitmentEmail.is_recruitment == True, RecruitmentEmail.processed_status == "unprocessed")
            .order_by(RecruitmentEmail.id.asc())
            .first()
        )
        if not sample:
            sample = db.query(RecruitmentEmail).filter(RecruitmentEmail.source == "sample", RecruitmentEmail.is_recruitment == True).order_by(RecruitmentEmail.id.asc()).first()
        if not sample:
            raise HTTPException(status_code=404, detail="No sample recruitment emails found")
        email_id = sample.id

    try:
        run = create_workflow_run(
            db,
            email_id=email_id,
            drive_id=drive_id,
            execution_mode="sandbox" if payload.is_demo else payload.execution_mode,
            autopilot=True if (payload.is_demo and payload.autopilot is None) else payload.autopilot,
            is_demo=payload.is_demo,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if background:
        launch_workflow_in_background(run.id)
        return _serialize_run(run, db)

    completed = execute_workflow_run(db, run.id)
    return _serialize_run(completed, db)


@router.post("/api/agent/start")
def start_agent(db: Session = Depends(get_db)):
    from app.routes.auth_dashboard import _set_setting, _get_setting
    if not _get_setting(db, "autopilot_enabled", False):
        _set_setting(db, "gmail_since", datetime.now(timezone.utc).isoformat())
    _set_setting(db, "autopilot_enabled", True)
    _set_setting(db, "pause_future_processing", False)
    db.commit()
    return get_agent_status(db)


@router.post("/api/agent/stop")
def stop_agent(db: Session = Depends(get_db)):
    from app.routes.auth_dashboard import _set_setting
    _set_setting(db, "autopilot_enabled", False)
    _set_setting(db, "pause_future_processing", True)
    db.commit()
    return get_agent_status(db)


@router.get("/api/agent/status")
def get_agent_status(db: Session = Depends(get_db)):
    latest = db.query(WorkflowRun).order_by(WorkflowRun.id.desc()).first()
    pause_row = db.query(AppSetting).filter(AppSetting.key == "pause_future_processing").first()
    mode_row = db.query(AppSetting).filter(AppSetting.key == "execution_mode").first()
    auto_row = db.query(AppSetting).filter(AppSetting.key == "autopilot_enabled").first()
    pending_approvals = db.query(WorkflowRun).filter(WorkflowRun.status == "waiting_approval").count()

    paused = bool(pause_row.value_json) if pause_row else False
    if paused:
        status = "paused"
    elif latest and latest.status == "running":
        status = "running"
    elif pending_approvals > 0:
        status = "waiting_approval"
    else:
        status = "online"

    from app.models import IntegrationSetting
    from app.routes.auth_dashboard import _get_setting
    from app.main import scheduler
    mailbox = db.query(IntegrationSetting).filter_by(provider="gmail").first()
    job = scheduler.get_job("gmail_poll") if scheduler.running else None
    monitoring = bool(job and mode_row and mode_row.value_json == "live" and auto_row and auto_row.value_json
                      and not paused and mailbox and mailbox.status == "connected")
    return {
        "gmail_monitoring": monitoring,
        "gmail_account": mailbox.account_email if mailbox else None,
        "gmail_detected_count": db.query(RecruitmentEmail).filter_by(source="gmail").count(),
        "gmail_last_sync": _get_setting(db, "gmail_last_sync", None),
        "gmail_sync_error": _get_setting(db, "gmail_sync_error", None),
        "gmail_next_sync": job.next_run_time.isoformat() if monitoring and job.next_run_time else None,
        "agent_status": status,
        "paused": paused,
        "execution_mode": mode_row.value_json if mode_row else "sandbox",
        "autopilot_enabled": bool(auto_row.value_json) if auto_row else False,
        "pending_approvals": pending_approvals,
        "current_workflow": _serialize_run(latest, db) if latest else None,
    }


@router.get("/api/agent/stream")
async def stream_agent_status(run_id: Optional[int] = None):
    """Server-Sent Events endpoint streaming real database workflow state transitions."""
    async def event_generator():
        last_snapshot = None
        for _ in range(120):
            db = SessionLocal()
            try:
                if run_id:
                    run = db.query(WorkflowRun).filter(WorkflowRun.id == run_id).first()
                else:
                    run = db.query(WorkflowRun).order_by(WorkflowRun.id.desc()).first()
                if run:
                    payload = _serialize_run(run, db)
                    encoded = json.dumps(payload)
                    if encoded != last_snapshot:
                        last_snapshot = encoded
                        yield f"data: {encoded}\n\n"
                    if run.status in ("completed", "failed", "partially_completed", "cancelled", "waiting_approval"):
                        break
            finally:
                db.close()
            await asyncio.sleep(0.4)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/api/agent/approve")
def approve_workflow(payload: AgentApprovalRequest, db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter(WorkflowRun.id == payload.workflow_run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")

    if run.status != "waiting_approval":
        raise HTTPException(409, "Only a workflow awaiting approval can be approved.")
    if run.execution_mode == "live" and payload.updated_requirements:
        raise HTTPException(422, "Use the recruitment drive editor to correct its criteria before approving.")

    # Apply coordinator overrides if provided during review (e.g., clarifying ambiguous criteria)
    if payload.updated_requirements and run.drive_id:
        drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if drive:
            for k, v in payload.updated_requirements.items():
                if k in {"min_cgpa", "max_active_backlogs", "eligible_departments", "eligible_batches", "excluded_departments", "required_skills"}:
                    setattr(drive, k, v)
            drive.missing_information = []
            db.flush()

    resumed = execute_workflow_run(db, run.id, resume_after_approval=True)
    return _serialize_run(resumed, db)


@router.post("/api/agent/reject")
def reject_workflow(payload: AgentRejectRequest, db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter(WorkflowRun.id == payload.workflow_run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    run.status = "cancelled"
    run.decision_summary = f"Rejected by coordinator: {payload.reason}"
    for st in db.query(WorkflowStep).filter(WorkflowStep.workflow_run_id == run.id, WorkflowStep.status.in_(["pending", "requires_approval"])).all():
        st.status = "skipped"
        st.decision_explanation = f"Cancelled: {payload.reason}"
    db.add(
        AuditLog(
            workflow_run_id=run.id,
            actor="Coordinator",
            action="Rejected workflow execution",
            tool_used="ApprovalController",
            execution_status="info",
            decision_explanation=payload.reason,
        )
    )
    db.commit()
    db.refresh(run)
    return _serialize_run(run, db)


@router.get("/api/workflows")
def list_workflows(db: Session = Depends(get_db)):
    runs = db.query(WorkflowRun).order_by(WorkflowRun.id.desc()).all()
    return {"items": [_serialize_run(r, db) for r in runs]}


@router.get("/api/workflows/{workflow_id}")
def get_workflow(workflow_id: int, db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter(WorkflowRun.id == workflow_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    return _serialize_run(run, db)


@router.post("/api/workflows/{workflow_id}/retry")
def retry_workflow(workflow_id: int, db: Session = Depends(get_db)):
    try:
        run = retry_failed_step(db, workflow_id)
        return _serialize_run(run, db)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/api/workflows/{workflow_id}/report")
def download_workflow_report(workflow_id: int, db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter(WorkflowRun.id == workflow_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    data = _serialize_run(run, db)
    content = json.dumps(data, indent=2)
    return StreamingResponse(
        iter([content]),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=campuspilot_workflow_{workflow_id}_report.json"},
    )

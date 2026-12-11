"""Registrations, Notifications, Calendar, Integrations, Analytics, and Audit Logs endpoints."""
from __future__ import annotations

from hmac import compare_digest
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from fastapi import Request, Response

oauth_lock = Lock()
oauth_attempts: dict[str, tuple[str, str, float]] = {}

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agents.workflow_engine import dispatch_drive_notifications
from app.config import settings
from app.database import get_db
from app.integrations import google_client
from app.models import (
    AppSetting,
    AuditLog,
    ExternalOperation,
    CalendarEvent,
    EligibilityResult,
    IntegrationSetting,
    Notification,
    RecruitmentDrive,
    RecruitmentEmail,
    Registration,
    Student,
    WorkflowRun,
    WorkflowStep,
)
from app.models.schemas import (
    CalendarEventCreate,
    NotificationSendRequest,
    RegistrationCreateRequest,
)
from app.services.calendar_service import detect_calendar_conflicts, generate_ics_file
from app.services.eligibility_service import evaluate_student_against_drive

router = APIRouter(tags=["Operations, Integrations & Analytics"])


# --- Registrations ---

@router.get("/api/registrations")
def list_registrations(drive_id: Optional[int] = None, db: Session = Depends(get_db)):
    if not drive_id:
        first_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.is_archived == False).order_by(RecruitmentDrive.id.desc()).first()
        drive_id = first_drive.id if first_drive else None

    q = db.query(Registration)
    if drive_id:
        q = q.filter(Registration.drive_id == drive_id)
    regs = q.order_by(Registration.registered_at.desc()).all()

    eligible_students = []
    if drive_id:
        eligible_students = (
            db.query(EligibilityResult, Student)
            .join(Student, EligibilityResult.student_id == Student.id)
            .filter(EligibilityResult.drive_id == drive_id, EligibilityResult.status == "eligible")
            .all()
        )

    eligible_count = len(eligible_students)
    registered_count = len(regs)
    pending_count = max(0, eligible_count - registered_count)
    reg_pct = round((registered_count / eligible_count) * 100.0, 1) if eligible_count > 0 else 0.0

    dept_counts: dict[str, dict[str, int]] = {}
    reg_regnos = {r.reg_number for r in regs}
    for _er, st in eligible_students:
        if st.department not in dept_counts:
            dept_counts[st.department] = {"department": st.department, "eligible": 0, "registered": 0}
        dept_counts[st.department]["eligible"] += 1
        if st.reg_number in reg_regnos:
            dept_counts[st.department]["registered"] += 1

    return {
        "drive_id": drive_id,
        "stats": {
            "eligible_count": eligible_count,
            "registered_count": registered_count,
            "pending_count": pending_count,
            "registration_percentage": reg_pct,
            "department_breakdown": list(dept_counts.values()),
        },
        "items": [
            {
                "id": r.id,
                "drive_id": r.drive_id,
                "student_id": r.student_id,
                "student_name": r.student_name,
                "reg_number": r.reg_number,
                "email": r.email,
                "department": r.department,
                "cgpa": r.cgpa,
                "confirmed_participation": r.confirmed_participation,
                "source": r.source,
                "registered_at": r.registered_at.isoformat(),
            }
            for r in regs
        ],
    }


@router.post("/api/registrations", status_code=201)
def create_registration(payload: RegistrationCreateRequest, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == payload.drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")

    if not payload.confirmed_participation:
        raise HTTPException(status_code=400, detail="Participation confirmation is required")

    # Prevent duplicate registrations
    dup = db.query(Registration).filter(
        Registration.drive_id == payload.drive_id,
        Registration.reg_number == payload.reg_number.strip(),
    ).first()
    if dup:
        raise HTTPException(status_code=409, detail="Student is already registered for this recruitment drive")

    student = db.query(Student).filter(Student.reg_number == payload.reg_number.strip()).first()
    if not student:
        raise HTTPException(
            status_code=404,
            detail=f"No student record found for registration number '{payload.reg_number}'",
        )

    # Deterministically validate eligibility before accepting registration
    elig = evaluate_student_against_drive(student, drive)
    if elig["status"] != "eligible":
        raise HTTPException(
            status_code=403,
            detail=f"Registration rejected by Eligibility Engine: {elig['explanation']}",
        )

    reg = Registration(
        drive_id=drive.id,
        student_id=student.id,
        student_name=payload.student_name.strip(),
        reg_number=student.reg_number,
        email=payload.email.strip().lower(),
        department=student.department,
        cgpa=student.cgpa,
        confirmed_participation=payload.confirmed_participation,
        source="local_form",
    )
    db.add(reg)
    student.registration_status = "registered"
    db.add(
        AuditLog(
            actor="RegistrationPortal",
            action=f"Registered {student.name} ({student.reg_number}) for {drive.company_name}",
            tool_used="RegistrationValidator",
            execution_status="success",
            decision_explanation=elig["explanation"],
        )
    )
    db.commit()
    db.refresh(reg)
    return {
        "id": reg.id,
        "drive_id": reg.drive_id,
        "student_id": reg.student_id,
        "student_name": reg.student_name,
        "reg_number": reg.reg_number,
        "department": reg.department,
        "cgpa": reg.cgpa,
        "source": reg.source,
        "registered_at": reg.registered_at.isoformat(),
    }


@router.post("/api/registrations/sync-forms")
def sync_google_forms(drive_id: int, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    if not drive.google_form_id:
        raise HTTPException(status_code=400, detail="No Google Form is linked to this drive")
    try:
        from app.services.registration_sync import sync_form
        result = sync_form(db, drive)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"drive_id": drive_id, **result}


# --- Notifications ---

@router.get("/api/notifications")
def list_notifications(drive_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Notification)
    if drive_id:
        q = q.filter(Notification.drive_id == drive_id)
    items = q.order_by(Notification.created_at.desc()).all()
    return {
        "total": len(items),
        "items": [
            {
                "id": n.id,
                "drive_id": n.drive_id,
                "student_id": n.student_id,
                "recipient_name": n.recipient_name,
                "recipient_email": n.recipient_email,
                "notification_type": n.notification_type,
                "subject": n.subject,
                "body": n.body,
                "registration_link": n.registration_link,
                "channel": n.channel,
                "status": n.status,
                "external_message_id": n.external_message_id,
                "failure_reason": n.failure_reason,
                "sent_at": n.sent_at.isoformat() if n.sent_at else None,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.post("/api/notifications")
def send_notifications(payload: NotificationSendRequest, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == payload.drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")
    mode_row = db.query(AppSetting).filter(AppSetting.key == "execution_mode").first()
    mode = mode_row.value_json if mode_row else settings.DEFAULT_EXECUTION_MODE

    try:
        res = dispatch_drive_notifications(
            db,
            drive,
            notification_type=payload.notification_type,
            execution_mode=mode,
            only_student_ids=payload.student_ids,
        )
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.add(
        AuditLog(
            actor="NotificationSystem",
            action=f"Dispatched {payload.notification_type} notifications for {drive.company_name}",
            tool_used="GmailAdapter" if mode == "live" else "SandboxOutbox",
            execution_status="success" if res["failed_count"] == 0 else "failed",
            decision_explanation=f"Sent/Queued={res['sent_count']}, Skipped={res['skipped_count']}, Failed={res['failed_count']}",
        )
    )
    db.commit()
    return res


@router.post("/api/notifications/{notification_id}/retry")
def retry_notification(notification_id: int, db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notification_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    mode_row = db.query(AppSetting).filter(AppSetting.key == "execution_mode").first()
    mode = mode_row.value_json if mode_row else "sandbox"
    if mode == "live" or n.channel == "gmail":
        raise HTTPException(409, "Check Gmail Sent before taking corrective action for a live notification.")
    else:
        n.channel = "sandbox_outbox"
        n.status = "sandbox_queued"
        n.failure_reason = None
        n.sent_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": n.id, "status": n.status, "failure_reason": n.failure_reason}


# --- Calendar & Conflict Detection ---

@router.get("/api/calendar")
def list_calendar_events(db: Session = Depends(get_db)):
    events = db.query(CalendarEvent).order_by(CalendarEvent.start_time.asc()).all()
    return {
        "items": [
            {
                "id": ev.id,
                "drive_id": ev.drive_id,
                "title": ev.title,
                "event_type": ev.event_type,
                "start_time": ev.start_time.isoformat(),
                "end_time": ev.end_time.isoformat(),
                "location": ev.location,
                "description": ev.description,
                "source": ev.source,
                "external_event_id": ev.external_event_id,
                "ics_file_path": ev.ics_file_path,
                "has_conflict": ev.has_conflict,
                "conflict_details": ev.conflict_details,
                "approval_status": ev.approval_status,
            }
            for ev in events
        ]
    }


@router.post("/api/calendar", status_code=201)
def create_calendar_event(payload: CalendarEventCreate, db: Session = Depends(get_db)):
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    conflicts = detect_calendar_conflicts(
        db, payload.start_time, payload.end_time, drive_id=payload.drive_id
    )
    ev = CalendarEvent(
        drive_id=payload.drive_id,
        title=payload.title.strip(),
        event_type=payload.event_type,
        start_time=payload.start_time,
        end_time=payload.end_time,
        location=payload.location,
        description=payload.description,
        source="sandbox_ics",
        has_conflict=conflicts["has_conflict"],
        conflict_details=conflicts if conflicts["has_conflict"] else None,
        approval_status="pending_approval" if conflicts["has_conflict"] else "approved",
    )
    db.add(ev)
    db.flush()
    generate_ics_file(ev)
    ev.ics_file_path = f"/api/calendar/{ev.id}/ics"
    db.commit()
    db.refresh(ev)
    return {
        "id": ev.id,
        "title": ev.title,
        "has_conflict": ev.has_conflict,
        "conflict_details": ev.conflict_details,
        "approval_status": ev.approval_status,
        "ics_file_path": ev.ics_file_path,
    }


@router.post("/api/calendar/{event_id}/resolve")
def resolve_calendar_conflict(
    event_id: int,
    new_start_time: Optional[datetime] = None,
    new_end_time: Optional[datetime] = None,
    approve_overlap: bool = False,
    db: Session = Depends(get_db),
):
    ev = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Calendar event not found")

    if new_start_time and new_end_time:
        ev.start_time = new_start_time
        ev.end_time = new_end_time
        conflicts = detect_calendar_conflicts(db, new_start_time, new_end_time, exclude_event_id=ev.id, drive_id=ev.drive_id)
        ev.has_conflict = conflicts["has_conflict"]
        ev.conflict_details = conflicts if conflicts["has_conflict"] else None
        ev.approval_status = "approved" if not conflicts["has_conflict"] else "pending_approval"
        generate_ics_file(ev)
    elif approve_overlap:
        ev.approval_status = "approved"

    db.commit()
    return {"id": ev.id, "has_conflict": ev.has_conflict, "approval_status": ev.approval_status}


@router.get("/api/calendar/{event_id}/ics")
def download_event_ics(event_id: int, db: Session = Depends(get_db)):
    ev = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    filename = generate_ics_file(ev)
    filepath = settings.sandbox_exports_dir / filename
    return FileResponse(path=str(filepath), media_type="text/calendar", filename=filename)


# --- Integrations ---

@router.get("/api/integrations")
def list_integrations(db: Session = Depends(get_db)):
    rows = db.query(IntegrationSetting).order_by(IntegrationSetting.id.asc()).all()
    return {
        "google_oauth_configured": settings.google_oauth_configured,
        "gemini_configured": settings.gemini_configured,
        "items": [
            {
                "id": r.id,
                "provider": r.provider,
                "display_name": r.display_name,
                "is_connected": r.is_connected,
                "status": r.status,
                "account_email": r.account_email,
                "scopes": r.scopes or [],
                "last_tested_at": r.last_tested_at.isoformat() if r.last_tested_at else None,
                "last_operation_at": r.last_operation_at.isoformat() if r.last_operation_at else None,
                "last_operation_summary": r.last_operation_summary,
                "last_error": r.last_error,
            }
            for r in rows
        ],
    }


@router.get("/api/auth/google/connect")
def google_connect(response: Response, provider: str = "gmail"):
    with oauth_lock:
        now = monotonic()
        for key in list(oauth_attempts):
            if oauth_attempts[key][2] <= now:
                del oauth_attempts[key]
        state, verifier = token_urlsafe(32), token_urlsafe(64)
        try:
            url = google_client.build_google_auth_url(state, verifier, provider)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        oauth_attempts[state] = (verifier, provider, now + 600)
    response.set_cookie("campuspilot_oauth", state, max_age=600, httponly=True,
                        samesite="lax", secure=settings.BACKEND_URL.startswith("https:"),
                        path="/api/auth/google/callback")
    return {"auth_url": url}


@router.get("/api/auth/google/callback")
def google_oauth_callback(request: Request, state: str = "", code: str = "", error: str = "",
                          db: Session = Depends(get_db)):
    if not state or not compare_digest(state, request.cookies.get("campuspilot_oauth", "")):
        raise HTTPException(400, "Invalid OAuth state. Start the connection again.")
    with oauth_lock:
        attempt = oauth_attempts.pop(state, None)
    if not attempt or attempt[2] <= monotonic():
        raise HTTPException(400, "OAuth session expired. Start the connection again.")
    result = "denied" if error or not code else "connected"
    if result == "connected":
        try:
            google_client.exchange_google_code(db, code, state, attempt[0], attempt[1])
            db.add(AuditLog(actor="OAuth", action="Authorized Google Workspace",
                            tool_used="GoogleOAuth2", execution_status="success",
                            decision_explanation="Google returned a verified Gmail profile and offline consent."))
            db.commit()
        except Exception:
            db.rollback()
            result = "failed"
    response = RedirectResponse(f"{settings.FRONTEND_URL}/integrations?oauth={result}")
    response.delete_cookie("campuspilot_oauth", path="/api/auth/google/callback")
    return response


@router.get("/api/auth/google/status")
def google_status(db: Session = Depends(get_db)):
    gmail = db.query(IntegrationSetting).filter_by(provider="gmail").one()
    data = google_client.get_google_grant(db)
    return {"configured": settings.google_oauth_configured, "status": gmail.status,
            "account_email": gmail.account_email, "granted_scopes": data["scopes"] if data else []}


@router.post("/api/auth/google/disconnect")
def google_disconnect(db: Session = Depends(get_db)):
    google_client.disconnect_google_provider(db, "all")
    return {"disconnected": True}


@router.post("/api/integrations/test")
def test_integrations(db: Session = Depends(get_db)):
    return {provider: google_client.test_integration_connection(db, provider)
            for provider in ("gmail", "google_sheets", "google_forms", "google_calendar", "gemini")}


@router.post("/api/integrations/{provider}/test")
def test_integration(provider: str, db: Session = Depends(get_db)):
    res = google_client.test_integration_connection(db, provider)
    return res


@router.post("/api/integrations/{provider}/disconnect")
def disconnect_integration(provider: str, db: Session = Depends(get_db)):
    google_client.disconnect_google_provider(db, provider)
    db.add(
        AuditLog(
            actor="Coordinator",
            action=f"Disconnected integration '{provider}'",
            tool_used="IntegrationManager",
            execution_status="info",
            decision_explanation="OAuth tokens cleared from local database.",
        )
    )
    db.commit()
    return {"disconnected": True, "provider": provider}


# --- Analytics & Impact ---

@router.get("/api/analytics")
def get_analytics(db: Session = Depends(get_db)):
    mode_row = db.query(AppSetting).filter_by(key="execution_mode").first()
    mode = mode_row.value_json if mode_row else settings.DEFAULT_EXECUTION_MODE
    drive_ids = db.query(RecruitmentDrive.id).filter_by(execution_mode=mode)
    runs_query = db.query(WorkflowRun).filter_by(execution_mode=mode)
    run_ids = runs_query.with_entities(WorkflowRun.id)
    processed_emails = db.query(RecruitmentEmail).filter(
        RecruitmentEmail.processed_status == "processed",
        RecruitmentEmail.source == "gmail" if mode == "live" else RecruitmentEmail.source != "gmail",
    ).count()
    runs = runs_query.all()
    successful_workflows = [r for r in runs if r.status == "completed"]
    failed_workflows = [r for r in runs if r.status in {"failed", "partially_completed"}]

    eligible_total = (
        db.query(EligibilityResult.student_id)
        .filter(EligibilityResult.status == "eligible", EligibilityResult.drive_id.in_(drive_ids))
        .distinct()
        .count()
    )
    total_elig_records = db.query(EligibilityResult).filter(EligibilityResult.status == "eligible", EligibilityResult.drive_id.in_(drive_ids)).count()
    total_registrations = db.query(Registration).filter(Registration.drive_id.in_(drive_ids), Registration.approval_status == "approved").count()
    reg_conversion_rate = round((total_registrations / total_elig_records) * 100.0, 1) if total_elig_records > 0 else 0.0

    executed_actions = db.query(WorkflowStep).filter(WorkflowStep.status == "completed", WorkflowStep.workflow_run_id.in_(run_ids)).count()

    durations = [r.duration_seconds for r in successful_workflows if r.duration_seconds is not None]
    avg_duration_sec = round(sum(durations) / len(durations), 2) if durations else 0.0
    total_auto_sec = round(sum(durations), 2)

    manual_row = db.query(AppSetting).filter(AppSetting.key == "manual_completion_minutes").first()
    manual_mins = float(manual_row.value_json) if manual_row else 45.0
    automated_mins_per_wf = round((avg_duration_sec / 60.0), 3) if avg_duration_sec > 0 else 0.0
    time_saved_per_wf = round(manual_mins - automated_mins_per_wf, 2) if successful_workflows and manual_mins > 0 else 0.0
    pct_saved = round((time_saved_per_wf / manual_mins) * 100.0, 2) if (manual_mins > 0 and successful_workflows) else 0.0

    live_operations = db.query(ExternalOperation).join(WorkflowStep).filter(
        ExternalOperation.status != "skipped", WorkflowStep.workflow_run_id.in_(run_ids)).all()
    attempted_operations = sum(op.attempt_count for op in live_operations)
    verified_operations = sum(op.status == "verified" for op in live_operations)
    failed_operations = sum(op.status in {"failed", "unconfirmed"} for op in live_operations)
    verified_rate = round(100 * verified_operations / len(live_operations), 1) if live_operations else 0.0
    baseline_type = db.query(AppSetting).filter_by(key="manual_baseline_type").first()
    labeled_benchmark = _evaluate_labeled_eligibility_benchmark()

    before_after = [{"stage": "Average workflow", "manual_min": manual_mins,
                     "automated_min": automated_mins_per_wf}] if durations else []

    # Department eligibility breakdown
    dept_rows = (
        db.query(Student.department, func.count(EligibilityResult.id))
        .join(EligibilityResult, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.status == "eligible", EligibilityResult.drive_id.in_(drive_ids))
        .group_by(Student.department)
        .all()
    )

    return {
        "execution_mode": mode,
        "kpis": {
            "processed_emails": processed_emails,
            "successful_workflows": len(successful_workflows),
            "failed_workflows": len(failed_workflows),
            "total_eligible_students": eligible_total,
            "registration_conversion_rate": reg_conversion_rate,
            "executed_actions": executed_actions,
            "avg_workflow_duration_seconds": avg_duration_sec,
            "total_measured_automation_seconds": total_auto_sec,
            "manual_completion_minutes": manual_mins,
            "manual_baseline_type": baseline_type.value_json if baseline_type else "estimated",
            "time_saved_per_workflow_minutes": time_saved_per_wf,
            "percentage_time_saved": pct_saved,
            "eligibility_accuracy_percentage": labeled_benchmark["accuracy_percentage"],
            "eligibility_benchmark_cases": labeled_benchmark["total_cases"],
            "integration_success_rate": verified_rate,
            "external_actions_attempted": attempted_operations,
            "external_actions_verified": verified_operations,
            "external_actions_failed_or_unconfirmed": failed_operations,
        },
        "data_provenance": {
            "measured_fields": ["successful_workflows", "failed_workflows", "executed_actions", "avg_workflow_duration_seconds"],
            "coordinator_input_fields": ["manual_completion_minutes"],
            "labeled_benchmark_fields": ["eligibility_accuracy_percentage"],
        },
        "before_after_comparison": before_after,
        "department_eligibility": [{"department": d, "eligible_count": c} for d, c in dept_rows],
        "workflow_distribution": [
            {"name": "Completed", "value": len(successful_workflows), "color": "#10b981"},
            {"name": "Failed", "value": len(failed_workflows), "color": "#ef4444"},
            {"name": "Pending/Approval", "value": len([r for r in runs if r.status in ("pending", "waiting_approval", "running")]), "color": "#f59e0b"},
        ],
    }


def _evaluate_labeled_eligibility_benchmark() -> dict[str, Any]:
    """Run deterministic eligibility verification on labeled test cases to compute real accuracy."""
    drive = RecruitmentDrive(
        company_name="BenchmarkCorp",
        company_initials="BC",
        job_role="Engineer",
        eligible_batches=[2027],
        eligible_departments=["CSE", "IT", "AI&DS"],
        excluded_departments=[],
        min_cgpa=7.5,
        max_active_backlogs=0,
        required_skills=["Python|Java"],
        allow_placed_students=False,
        no_restrictions=False,
    )
    cases = [
        (Student(name="Case1", reg_number="B1", email="b1@x.edu", department="AI&DS", graduation_year=2027, cgpa=8.29, active_backlogs=0, skills=["Python"], placement_status="unplaced"), "eligible"),
        (Student(name="Case2", reg_number="B2", email="b2@x.edu", department="Civil", graduation_year=2027, cgpa=8.9, active_backlogs=0, skills=["Python"], placement_status="unplaced"), "ineligible"),
        (Student(name="Case3", reg_number="B3", email="b3@x.edu", department="CSE", graduation_year=2027, cgpa=7.2, active_backlogs=0, skills=["Java"], placement_status="unplaced"), "ineligible"),
        (Student(name="Case4", reg_number="B4", email="b4@x.edu", department="IT", graduation_year=2027, cgpa=8.1, active_backlogs=1, skills=["Java"], placement_status="unplaced"), "ineligible"),
        (Student(name="Case5", reg_number="B5", email="b5@x.edu", department="CSE", graduation_year=2027, cgpa=None, active_backlogs=0, skills=["Python"], placement_status="unplaced"), "requires_review"),
        (Student(name="Case6", reg_number="B6", email="b6@x.edu", department="CSE", graduation_year=2027, cgpa=8.5, active_backlogs=0, skills=["Python"], placement_status="placed", placed_company="ABC"), "ineligible"),
    ]
    passed = sum(1 for st, expected in cases if evaluate_student_against_drive(st, drive)["status"] == expected)
    return {
        "total_cases": len(cases),
        "passed_cases": passed,
        "accuracy_percentage": round((passed / len(cases)) * 100.0, 1),
    }


# --- Audit Logs ---

@router.get("/api/audit-logs")
def list_audit_logs(
    status: Optional[str] = None,
    workflow_run_id: Optional[int] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if status and status != "ALL":
        q = q.filter(AuditLog.execution_status == status)
    if workflow_run_id:
        q = q.filter(AuditLog.workflow_run_id == workflow_run_id)
    logs = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return {
        "total": len(logs),
        "items": [
            {
                "id": l.id,
                "workflow_run_id": l.workflow_run_id,
                "actor": l.actor,
                "action": l.action,
                "tool_used": l.tool_used,
                "execution_status": l.execution_status,
                "duration_ms": l.duration_ms,
                "decision_explanation": l.decision_explanation,
                "error_details": l.error_details,
                "external_resource_id": l.external_resource_id,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }

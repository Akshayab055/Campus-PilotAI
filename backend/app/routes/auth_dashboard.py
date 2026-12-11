"""Authentication, Dashboard Overview, and Coordinator Settings endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    AppSetting,
    AuditLog,
    CalendarEvent,
    EligibilityResult,
    IntegrationSetting,
    Notification,
    RecruitmentDrive,
    RecruitmentEmail,
    Registration,
    Student,
    User,
    WorkflowRun,
    WorkflowStep,
)
from app.models.schemas import LoginRequest, SettingsUpdateRequest
from app.utils.security import create_access_token, verify_access_token, verify_password

router = APIRouter(tags=["Auth, Dashboard & Settings"])


def _get_setting(db: Session, key: str, default: Any) -> Any:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    return row.value_json if row else default


def _set_setting(db: Session, key: str, value: Any) -> None:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row:
        row.value_json = value
    else:
        db.add(AppSetting(key=key, value_json=value))


@router.post("/api/auth/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token({"sub": user.email, "name": user.full_name, "role": user.role})
    response.set_cookie("campuspilot_session", token, httponly=True, samesite="lax",
                        secure=settings.BACKEND_URL.startswith("https:"), max_age=86400)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
    }


def require_coordinator(request: Request):
    authorization = request.headers.get("authorization", "")
    token = authorization.removeprefix("Bearer ") if authorization.startswith("Bearer ") else request.cookies.get("campuspilot_session", "")
    payload = verify_access_token(token)
    if not payload or payload.get("role") != "coordinator" or payload.get("sub") != settings.COORDINATOR_EMAIL.strip().lower():
        raise HTTPException(401, "Coordinator sign-in required")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and origin not in {settings.FRONTEND_URL, settings.BACKEND_URL}:
            raise HTTPException(403, "Untrusted request origin")
    return payload


@router.post("/api/auth/logout", dependencies=[Depends(require_coordinator)])
def logout(response: Response):
    response.delete_cookie("campuspilot_session")
    return {"ok": True}


@router.get("/api/auth/me")
def get_current_user(payload: dict = Depends(require_coordinator)):
    return {"email": payload["sub"], "full_name": payload["name"], "role": payload["role"]}


@router.get("/api/settings", dependencies=[Depends(require_coordinator)])
def get_settings(db: Session = Depends(get_db)):
    return {
        "execution_mode": _get_setting(db, "execution_mode", settings.DEFAULT_EXECUTION_MODE),
        "autopilot_enabled": bool(_get_setting(db, "autopilot_enabled", settings.DEFAULT_AUTOPILOT_ENABLED)),
        "manual_completion_minutes": float(_get_setting(db, "manual_completion_minutes", 0.0)),
        "manual_baseline_type": _get_setting(db, "manual_baseline_type", "estimated"),
        "coordinator_name": _get_setting(db, "coordinator_name", "Dr. Ananya Rao"),
        "pause_future_processing": bool(_get_setting(db, "pause_future_processing", False)),
        "gemini_configured": settings.gemini_configured,
        "google_oauth_configured": settings.google_oauth_configured,
    }


@router.put("/api/settings", dependencies=[Depends(require_coordinator)])
def update_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    if payload.execution_mode is not None:
        previous = _get_setting(db, "execution_mode", settings.DEFAULT_EXECUTION_MODE)
        if previous != "live" and payload.execution_mode == "live":
            _set_setting(db, "gmail_since", datetime.now(timezone.utc).isoformat())
        _set_setting(db, "execution_mode", payload.execution_mode)
    if payload.autopilot_enabled is not None:
        if payload.autopilot_enabled and not _get_setting(db, "autopilot_enabled", False):
            _set_setting(db, "gmail_since", datetime.now(timezone.utc).isoformat())
        _set_setting(db, "autopilot_enabled", payload.autopilot_enabled)
    if payload.manual_completion_minutes is not None:
        _set_setting(db, "manual_completion_minutes", payload.manual_completion_minutes)
    if payload.manual_baseline_type is not None:
        _set_setting(db, "manual_baseline_type", payload.manual_baseline_type)
    if payload.coordinator_name is not None:
        _set_setting(db, "coordinator_name", payload.coordinator_name)
    if payload.pause_future_processing is not None:
        _set_setting(db, "pause_future_processing", payload.pause_future_processing)
    db.commit()
    return get_settings(db)


@router.get("/api/dashboard", dependencies=[Depends(require_coordinator)])
def get_dashboard_overview(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)

    mode = _get_setting(db, "execution_mode", settings.DEFAULT_EXECUTION_MODE)
    drives = db.query(RecruitmentDrive).filter_by(execution_mode=mode, is_archived=False)
    drive_ids = drives.with_entities(RecruitmentDrive.id)
    runs_query = db.query(WorkflowRun).filter_by(execution_mode=mode)
    run_ids = runs_query.with_entities(WorkflowRun.id)
    total_drives = drives.count()
    total_students = db.query(Student).count()

    eligible_student_ids = {
        r[0]
        for r in db.query(EligibilityResult.student_id)
        .filter(EligibilityResult.status == "eligible", EligibilityResult.drive_id.in_(drive_ids))
        .distinct()
        .all()
    }
    eligible_students_count = len(eligible_student_ids)

    completed_steps = db.query(WorkflowStep).filter(WorkflowStep.status == "completed", WorkflowStep.workflow_run_id.in_(run_ids)).count()
    pending_approvals = runs_query.filter(WorkflowRun.status == "waiting_approval").count()

    runs = runs_query.all()
    completed_runs = [r for r in runs if r.status == "completed"]
    failed_runs = [r for r in runs if r.status in {"failed", "partially_completed"}]
    finished_count = len(completed_runs) + len(failed_runs)
    workflow_success_rate = round((len(completed_runs) / finished_count) * 100.0, 1) if finished_count > 0 else 0.0

    # Measured duration & time savings strictly from real WorkflowRun DB rows
    measured_automation_seconds = round(sum((r.duration_seconds or 0.0) for r in completed_runs), 2)
    manual_baseline_mins = float(_get_setting(db, "manual_completion_minutes", 45.0))
    total_manual_minutes = round(len(completed_runs) * manual_baseline_mins, 2)
    measured_time_saved_minutes = round(total_manual_minutes - measured_automation_seconds / 60.0, 2) if manual_baseline_mins > 0 else 0.0

    # Active agent status
    running_run = runs_query.filter(WorkflowRun.status == "running").first()
    paused = bool(_get_setting(db, "pause_future_processing", False))
    agent_status = "running" if running_run else ("paused" if paused else ("waiting_approval" if pending_approvals > 0 else "online"))

    # Eligibility distribution (across latest eligibility results)
    elig_dist_rows = (
        db.query(EligibilityResult.status, func.count(EligibilityResult.id))
        .filter(EligibilityResult.drive_id.in_(drive_ids))
        .group_by(EligibilityResult.status)
        .all()
    )
    elig_dist_map = {st: cnt for st, cnt in elig_dist_rows}
    eligibility_distribution = [
        {"name": "Eligible", "value": elig_dist_map.get("eligible", 0), "color": "#10b981"},
        {"name": "Ineligible", "value": elig_dist_map.get("ineligible", 0), "color": "#64748b"},
        {"name": "Requires Review", "value": elig_dist_map.get("requires_review", 0), "color": "#f59e0b"},
    ]

    # Department-wise eligibility breakdown
    dept_rows = (
        db.query(Student.department, EligibilityResult.status, func.count(EligibilityResult.id))
        .join(EligibilityResult, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.drive_id.in_(drive_ids))
        .group_by(Student.department, EligibilityResult.status)
        .all()
    )
    dept_map: dict[str, dict[str, Any]] = {}
    for dept, st, cnt in dept_rows:
        if dept not in dept_map:
            dept_map[dept] = {"department": dept, "eligible": 0, "ineligible": 0, "requires_review": 0}
        dept_map[dept][st] = cnt
    department_eligibility = list(dept_map.values())

    # Recruitment activity over recent drives/runs
    recent_drives_db = (
        drives
        .order_by(RecruitmentDrive.created_at.desc())
        .limit(8)
        .all()
    )
    recent_drives = []
    activity_chart = []
    for d in recent_drives_db:
        elig_c = (
            db.query(EligibilityResult)
            .filter(EligibilityResult.drive_id == d.id, EligibilityResult.status == "eligible")
            .count()
        )
        reg_c = db.query(Registration).filter(Registration.drive_id == d.id, Registration.approval_status == "approved").count()
        recent_drives.append(
            {
                "id": d.id,
                "company_name": d.company_name,
                "company_initials": d.company_initials,
                "job_role": d.job_role,
                "salary_package": d.salary_package,
                "eligible_count": elig_c,
                "registration_count": reg_c,
                "workflow_status": d.workflow_status,
                "execution_mode": d.execution_mode,
                "registration_deadline": d.registration_deadline.isoformat() if d.registration_deadline else None,
                "recruitment_date": d.recruitment_date.isoformat() if d.recruitment_date else None,
            }
        )
        activity_chart.append(
            {
                "name": d.company_name[:14],
                "eligible": elig_c,
                "registered": reg_c,
            }
        )
    activity_chart.reverse()

    # Upcoming deadlines
    upcoming_deadlines = [
        {
            "drive_id": d.id,
            "company_name": d.company_name,
            "job_role": d.job_role,
            "deadline": d.registration_deadline.isoformat(),
            "days_remaining": max(0, (d.registration_deadline.replace(tzinfo=timezone.utc) - now).days)
            if d.registration_deadline.tzinfo is None
            else max(0, (d.registration_deadline - now).days),
        }
        for d in drives.filter(RecruitmentDrive.registration_deadline >= now)
        .order_by(RecruitmentDrive.registration_deadline.asc())
        .limit(5)
        .all()
    ]

    # Live agent activity timeline
    recent_logs = db.query(AuditLog).filter(AuditLog.workflow_run_id.in_(run_ids)).order_by(AuditLog.created_at.desc()).limit(10).all()
    activity_timeline = [
        {
            "id": log.id,
            "workflow_run_id": log.workflow_run_id,
            "action": log.action,
            "tool_used": log.tool_used,
            "status": log.execution_status,
            "explanation": log.decision_explanation,
            "created_at": log.created_at.isoformat(),
        }
        for log in recent_logs
    ]

    # Integration connection status
    integrations = [
        {
            "provider": i.provider,
            "display_name": i.display_name,
            "is_connected": i.is_connected,
            "status": i.status,
            "account_email": i.account_email,
        }
        for i in db.query(IntegrationSetting).all()
    ]

    return {
        "coordinator_name": _get_setting(db, "coordinator_name", "Dr. Ananya Rao"),
        "execution_mode": mode,
        "autopilot_enabled": bool(_get_setting(db, "autopilot_enabled", settings.DEFAULT_AUTOPILOT_ENABLED)),
        "agent_status": agent_status,
        "metrics": {
            "total_drives": total_drives,
            "total_students": total_students,
            "eligible_students": eligible_students_count,
            "registered_students": db.query(Registration.reg_number).filter(
                Registration.drive_id.in_(drive_ids), Registration.approval_status == "approved").distinct().count(),
            "automated_actions_completed": completed_steps,
            "pending_approvals": pending_approvals,
            "measured_automation_seconds": measured_automation_seconds,
            "measured_time_saved_minutes": measured_time_saved_minutes,
            "estimated_manual_baseline_minutes": manual_baseline_mins,
            "workflow_success_rate": workflow_success_rate,
            "completed_workflows": len(completed_runs),
            "unprocessed_emails": db.query(RecruitmentEmail).filter(RecruitmentEmail.processed_status == "unprocessed",
                RecruitmentEmail.source == "gmail" if mode == "live" else RecruitmentEmail.source != "gmail").count(),
            "total_notifications": db.query(Notification).filter(Notification.drive_id.in_(drive_ids)).count(),
            "upcoming_events": db.query(CalendarEvent).filter(CalendarEvent.drive_id.in_(drive_ids)).count(),
        },
        "charts": {
            "recruitment_activity": activity_chart,
            "eligibility_distribution": eligibility_distribution,
            "department_eligibility": department_eligibility,
        },
        "recent_drives": recent_drives,
        "upcoming_deadlines": upcoming_deadlines,
        "activity_timeline": activity_timeline,
        "integrations": integrations,
    }

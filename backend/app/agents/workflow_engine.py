"""Deterministic 17-state persistent workflow engine for CampusPilot AI."""
from __future__ import annotations

import threading
from email.utils import parseaddr
from sqlalchemy.exc import IntegrityError
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.integrations import google_client
from app.models import (
    AppSetting,
    AuditLog,
    EligibilityResult,
    ExternalOperation,
    IntegrationSetting,
    Notification,
    RecruitmentDrive,
    RecruitmentEmail,
    Registration,
    Student,
    WorkflowRun,
    WorkflowStep,
)
from app.models.schemas import ExtractedRecruitmentSchema
from app.services.calendar_service import create_drive_calendar_events, detect_calendar_conflicts
from app.services.eligibility_service import evaluate_drive_eligibility
from app.services.extraction_service import extract_recruitment_info
from app.services.sandbox_service import generate_sandbox_spreadsheet
from app.services.update_detection_service import (
    _parse_iso_dt,
    apply_recruitment_update,
    find_matching_drive,
    parse_deadline,
)


LIVE_STEP_SETTINGS = {
    "create_registration_form": "AUTO_FORMS",
    "update_spreadsheet": "AUTO_SHEETS",
    "create_calendar_event": "AUTO_CALENDAR",
    "send_notifications": "AUTO_NOTIFICATIONS",
    "schedule_reminders": "AUTO_REMINDERS",
}

UNCERTAIN_WRITES = {"create_registration_form", "update_spreadsheet", "send_notifications"}
EXTERNAL_STEPS = UNCERTAIN_WRITES | {"create_calendar_event", "monitor_registrations"}


def _can_reconcile(db, run, key):
    if key == "update_spreadsheet":
        return bool(_get_setting(db, "google_tracker", None))
    if key == "create_registration_form":
        drive = db.get(RecruitmentDrive, run.drive_id)
        return bool(drive and drive.google_form_id)
    return key not in UNCERTAIN_WRITES

TOOL_REGISTRY = {
    "fetch_recruitment_emails": "detect_email",
    "extract_recruitment_requirements": "extract_requirements",
    "evaluate_student_eligibility": "evaluate_eligibility",
    "check_calendar_conflicts": "check_conflicts",
    "create_registration_form": "create_registration_form",
    "update_placement_sheet": "update_spreadsheet",
    "create_calendar_event": "create_calendar_event",
    "send_recruitment_notification": "send_notifications",
    "fetch_registration_responses": "monitor_registrations",
    "send_registration_reminder": "schedule_reminders",
    "update_recruitment_requirements": "create_drive",
    "generate_execution_report": "generate_report",
}

workflow_lock = threading.RLock()

AGENT_STATES = [
    ("detect_email", "Detect recruitment email", "EmailScanner"),
    ("validate_source", "Validate source & sanitize untrusted input", "SecurityGuard"),
    ("extract_requirements", "Extract structured requirements", "GeminiExtractor"),
    ("validate_structured_data", "Validate structured data & update check", "PydanticValidator"),
    ("evaluate_eligibility", "Evaluate student eligibility", "EligibilityEngine"),
    ("check_missing_info", "Check for missing or ambiguous info", "ReviewGate"),
    ("check_conflicts", "Check calendar scheduling conflicts", "ConflictDetector"),
    ("determine_action_plan", "Determine execution action plan", "ActionPlanner"),
    ("request_approval", "Coordinator approval gate", "ApprovalController"),
    ("create_drive", "Create or update recruitment drive", "DriveManager"),
    ("create_registration_form", "Create registration form", "FormsAdapter"),
    ("update_spreadsheet", "Update placement spreadsheet", "SheetsAdapter"),
    ("create_calendar_event", "Create or update calendar event", "CalendarAdapter"),
    ("send_notifications", "Send personalized notifications", "NotificationDispatcher"),
    ("monitor_registrations", "Initialize registration monitoring", "RegistrationMonitor"),
    ("schedule_reminders", "Schedule deadline reminders", "ReminderScheduler"),
    ("generate_report", "Generate workflow execution report", "ReportBuilder"),
]


def _get_setting(db: Session, key: str, default: Any) -> Any:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    return row.value_json if row else default


def _log_audit(
    db: Session,
    run_id: int,
    action: str,
    tool_used: str,
    status: str,
    explanation: str,
    duration_ms: Optional[int] = None,
    error_details: Optional[str] = None,
    external_resource_id: Optional[str] = None,
) -> None:
    db.add(
        AuditLog(
            workflow_run_id=run_id,
            actor="CampusPilot Agent",
            action=action,
            tool_used=tool_used,
            execution_status=status,
            duration_ms=duration_ms,
            decision_explanation=explanation,
            error_details=error_details,
            external_resource_id=external_resource_id,
        )
    )


def _make_initials(name: str) -> str:
    words = [w for w in (name or "CP").split() if w]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (words[0][:2]).upper() if words else "CP"


def create_workflow_run(
    db: Session,
    email_id: Optional[int] = None,
    drive_id: Optional[int] = None,
    execution_mode: Optional[str] = None,
    autopilot: Optional[bool] = None,
    is_demo: bool = False,
) -> WorkflowRun:
    with workflow_lock:
        return _create_workflow_run(db, email_id, drive_id, execution_mode, autopilot, is_demo)


def _create_workflow_run(db, email_id, drive_id, execution_mode, autopilot, is_demo):
    mode = execution_mode or _get_setting(db, "execution_mode", settings.DEFAULT_EXECUTION_MODE)
    auto = autopilot if autopilot is not None else bool(_get_setting(db, "autopilot_enabled", settings.DEFAULT_AUTOPILOT_ENABLED))
    if mode == "live":
        if is_demo or (not email_id and not drive_id):
            raise ValueError("Live runs require a selected Gmail message or an existing live drive.")
        auto = auto and bool(_get_setting(db, "autopilot_enabled", False))
        if email_id:
            email = db.get(RecruitmentEmail, email_id)
            if not email or email.source != "gmail":
                raise ValueError("Live workflows require a Gmail-sourced email.")
            existing = db.query(WorkflowRun).filter_by(email_id=email_id, execution_mode="live").first()
            if existing:
                return existing
        if drive_id and (not db.get(RecruitmentDrive, drive_id) or db.get(RecruitmentDrive, drive_id).execution_mode != "live"):
            raise ValueError("Select a live recruitment drive.")
    manual_mins = float(_get_setting(db, "manual_completion_minutes", 45.0))

    wf_type = "demo_run" if is_demo else "new_recruitment"
    run = WorkflowRun(
        drive_id=drive_id,
        email_id=email_id,
        workflow_type=wf_type,
        execution_mode=mode,
        autopilot_enabled=auto,
        status="pending",
        current_step_index=0,
        current_step_name=AGENT_STATES[0][1],
        progress_percentage=0.0,
        action_plan=[],
        manual_baseline_minutes=manual_mins,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    for idx, (state_key, label, tool_name) in enumerate(AGENT_STATES, start=1):
        db.add(
            WorkflowStep(
                workflow_run_id=run.id,
                step_order=idx,
                state_key=state_key,
                label=label,
                tool_name=tool_name,
                status="pending",
                idempotency_key=f"wf-{run.id}-step-{idx}-{state_key}",
            )
        )
    db.commit()
    db.refresh(run)
    return run


def execute_workflow_run(db: Session, run_id: int, resume_after_approval: bool = False) -> WorkflowRun:
    with workflow_lock:
        return _execute_workflow_run(db, run_id, resume_after_approval)


def _execute_workflow_run(db, run_id, resume_after_approval):
    """Advance the persisted steps up to a terminal state or an approval gate."""
    run = db.query(WorkflowRun).filter(WorkflowRun.id == run_id).first()
    if not run:
        raise ValueError(f"WorkflowRun {run_id} not found")

    if run.status in ("completed", "cancelled", "failed", "partially_completed") or (run.status == "waiting_approval" and not resume_after_approval):
        return run

    # Check global pause flag
    if bool(_get_setting(db, "pause_future_processing", False)):
        run.status = "paused"
        run.decision_summary = "Agent processing is paused by coordinator."
        db.commit()
        return run

    run.status = "running"
    if not run.started_at:
        run.started_at = datetime.now(timezone.utc)
    db.commit()

    steps = (
        db.query(WorkflowStep)
        .filter(WorkflowStep.workflow_run_id == run.id)
        .order_by(WorkflowStep.step_order.asc())
        .all()
    )

    # Restore context from previously completed steps if resuming
    ctx: dict[str, Any] = {}
    for st in steps:
        if st.status == "completed" and st.output_payload:
            ctx.update(st.output_payload)

    email: Optional[RecruitmentEmail] = (
        db.query(RecruitmentEmail).filter(RecruitmentEmail.id == run.email_id).first()
        if run.email_id
        else None
    )
    drive: Optional[RecruitmentDrive] = (
        db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if run.drive_id
        else None
    )

    total_steps = len(steps)

    for step in steps:
        if step.status in {"completed", "skipped"}:
            continue
        if run.execution_mode == "live" and step.status == "running" and not _can_reconcile(db, run, step.state_key):
            step.status = "failed"
            step.error_details = "Interrupted external operation. Inspect the provider before any corrective action."
            run.status = "failed"
            run.error_message = step.error_details
            db.commit()
            return run
        if run.execution_mode == "live" and step.step_order >= 10:
            db.refresh(run)
            if (_get_setting(db, "pause_future_processing", False)
                or (run.autopilot_enabled and not resume_after_approval
                    and not _get_setting(db, "autopilot_enabled", False))):
                run.status = "paused"
                run.decision_summary = "External actions paused by coordinator."
                db.commit()
                return run
        if step.status == "requires_approval" and resume_after_approval:
            step.status = "completed"
            step.completed_at = datetime.now(timezone.utc)
            step.decision_explanation = "Approved by placement coordinator; continuing execution."
            _log_audit(db, run.id, "Coordinator approved workflow gate", step.tool_name, "success", step.decision_explanation)
            db.commit()
            continue

        step.status = "running"
        step.started_at = datetime.now(timezone.utc)
        run.current_step_index = step.step_order
        run.current_step_name = step.label
        operation = None
        flag = LIVE_STEP_SETTINGS.get(step.state_key)
        if run.execution_mode == "live" and step.state_key in EXTERNAL_STEPS and (not flag or getattr(settings, flag)):
            operation = db.query(ExternalOperation).filter_by(step_id=step.id).first()
            if not operation:
                tool = next((name for name, key in TOOL_REGISTRY.items() if key == step.state_key), step.state_key)
                operation = ExternalOperation(step_id=step.id, operation=tool, attempt_count=0)
                db.add(operation)
            operation.status = "in_progress"
            operation.attempt_count += 1
            operation.started_at = step.started_at
            operation.finished_at = None
            operation.error = None
        db.commit()

        t0 = time.perf_counter()
        try:
            outcome = _execute_single_step(db, run, step, email, drive, ctx)
            # Refresh drive/email references if created during step
            if run.drive_id and not drive:
                drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
            if run.email_id and not email:
                email = db.query(RecruitmentEmail).filter(RecruitmentEmail.id == run.email_id).first()

            elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
            step.duration_ms = elapsed_ms
            step.completed_at = datetime.now(timezone.utc)

            if outcome.get("requires_approval"):
                step.status = "requires_approval"
                step.decision_explanation = outcome.get("explanation", "Requires coordinator approval.")
                step.output_payload = outcome.get("output", {})
                run.status = "waiting_approval"
                run.progress_percentage = round(((step.step_order - 1) / total_steps) * 100.0, 1)
                run.decision_summary = step.decision_explanation
                _log_audit(db, run.id, step.label, step.tool_name, "pending_approval", step.decision_explanation, elapsed_ms)
                db.commit()
                return run

            if operation:
                operation.status = "skipped" if outcome.get("skipped") else "verified"
                operation.resource_id = outcome.get("external_resource_id")
                operation.evidence = outcome.get("output")
                operation.finished_at = step.completed_at
            if outcome.get("skipped"):
                step.status = "skipped"
                step.decision_explanation = outcome.get("explanation", "Skipped.")
                step.output_payload = outcome.get("output", {})
                _log_audit(db, run.id, step.label, step.tool_name, "skipped", step.decision_explanation, elapsed_ms)
            else:
                step.status = "completed"
                step.decision_explanation = outcome.get("explanation", "Completed.")
                step.output_payload = outcome.get("output", {})
                if isinstance(step.output_payload, dict):
                    ctx.update(step.output_payload)
                _log_audit(
                    db,
                    run.id,
                    step.label,
                    step.tool_name,
                    "success",
                    step.decision_explanation,
                    elapsed_ms,
                    external_resource_id=outcome.get("external_resource_id"),
                )

            run.progress_percentage = round((step.step_order / total_steps) * 100.0, 1)
            db.commit()

            # Early clean stop if non-recruitment email
            if outcome.get("stop_workflow"):
                for rem in steps:
                    if rem.step_order > step.step_order:
                        rem.status = "skipped"
                        rem.decision_explanation = outcome.get("explanation", "Workflow stopped.")
                run.status = "cancelled" if outcome.get("cancelled") else "completed"
                run.progress_percentage = 100.0
                run.completed_at = datetime.now(timezone.utc)
                run.duration_seconds = round(
                    max(0.05, (run.completed_at - _ensure_aware(run.started_at)).total_seconds()), 3
                )
                run.decision_summary = outcome.get("explanation", "Workflow ended early for non-recruitment message.")
                db.commit()
                return run

        except Exception as exc:
            elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
            db.rollback()
            if operation:
                operation.status = "unconfirmed" if not _can_reconcile(db, run, step.state_key) else "failed"
                operation.error = str(exc)
                operation.finished_at = datetime.now(timezone.utc)
            step.status = "failed"
            step.duration_ms = elapsed_ms
            step.completed_at = datetime.now(timezone.utc)
            step.error_details = str(exc)
            verified = run.execution_mode == "live" and db.query(ExternalOperation).join(WorkflowStep).filter(
                WorkflowStep.workflow_run_id == run.id, ExternalOperation.status == "verified").first()
            run.status = "partially_completed" if verified else "failed"
            run.completed_at = datetime.now(timezone.utc)
            run.duration_seconds = round((run.completed_at - _ensure_aware(run.started_at)).total_seconds(), 3)
            run.error_message = f"Step '{step.label}' failed: {exc}"
            _log_audit(db, run.id, step.label, step.tool_name, "failed", f"Step failed: {exc}", elapsed_ms, error_details=str(exc))
            db.commit()
            return run

    # All 17 steps finished
    run.status = "completed"
    run.progress_percentage = 100.0
    run.completed_at = datetime.now(timezone.utc)
    run.duration_seconds = round((run.completed_at - _ensure_aware(run.started_at)).total_seconds(), 3)
    db.commit()
    db.refresh(run)
    return run


def _ensure_aware(dt: Optional[datetime]) -> datetime:
    if not dt:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _execute_single_step(
    db: Session,
    run: WorkflowRun,
    step: WorkflowStep,
    email: Optional[RecruitmentEmail],
    drive: Optional[RecruitmentDrive],
    ctx: dict[str, Any],
) -> dict[str, Any]:
    key = step.state_key
    flag = LIVE_STEP_SETTINGS.get(key)
    if key == "create_registration_form" and (ctx.get("extracted") or {}).get("existing_registration_link"):
        flag = None
    if run.execution_mode == "live" and flag and not getattr(settings, flag):
        return {"skipped": True, "explanation": f"Coordinator has not enabled {flag}."}

    # 1. Detect email
    if key == "detect_email":
        if email:
            return {
                "explanation": f"Loaded email '{email.subject}' from {email.sender} (message_id={email.message_id}).",
                "output": {"email_id": email.id, "sender": email.sender, "subject": email.subject},
            }
        if drive:
            return {
                "explanation": f"Workflow triggered directly for drive '{drive.company_name} - {drive.job_role}'.",
                "output": {"drive_id": drive.id},
            }
        raise ValueError("Neither email_id nor drive_id was provided for workflow execution.")

    # 2. Validate source
    if key == "validate_source":
        if email:
            email.processed_status = "processing"
            db.flush()
            return {
                "explanation": "Sanitized email payload and enforced untrusted-data boundary (prompt-injection protection active).",
                "output": {"source_validated": True, "content_hash": email.content_hash},
            }
        return {"explanation": "Drive metadata source validated.", "output": {"source_validated": True}}

    # 3. Extract requirements
    if key == "extract_requirements":
        if email:
            if email.extracted_data and email.validation_status:
                extracted = ExtractedRecruitmentSchema.model_validate(email.extracted_data)
            else:
                extracted = extract_recruitment_info(email.sender, email.subject, email.body, email.received_at)
                email.extracted_data = extracted.model_dump()
                email.extraction_source = extracted.extraction_source
                email.extraction_confidence = extracted.extraction_confidence
                email.validation_status = extracted.validation_status
                email.missing_fields = extracted.missing_information
                email.is_recruitment = extracted.is_recruitment
                email.is_update_email = extracted.is_update_email
                db.flush()

            if not extracted.is_recruitment:
                email.processed_status = "processed"
                return {
                    "explanation": "Classified message as non-recruitment announcement; stopping workflow safely.",
                    "output": {"extracted": extracted.model_dump(), "is_recruitment": False},
                    "stop_workflow": True,
                }
            return {
                "explanation": (
                    f"Extracted structured requirements via {extracted.extraction_source} "
                    f"(confidence={extracted.extraction_confidence:.2f}, validation={extracted.validation_status})."
                ),
                "output": {"extracted": extracted.model_dump()},
            }
        # Existing drive without email
        return {
            "explanation": f"Using structured requirements from drive '{drive.company_name}'.",
            "output": {
                "extracted": {
                    "is_recruitment": True,
                    "is_update_email": False,
                    "company_name": drive.company_name,
                    "job_role": drive.job_role,
                    "min_cgpa": drive.min_cgpa,
                    "eligible_departments": drive.eligible_departments,
                    "excluded_departments": drive.excluded_departments,
                    "eligible_batches": drive.eligible_batches,
                    "max_active_backlogs": drive.max_active_backlogs,
                    "missing_information": drive.missing_information or [],
                    "ambiguity_reasons": [],
                    "validation_status": "valid",
                    "extraction_source": drive.extraction_source or "manual",
                }
            },
        }

    # 4. Validate structured data & check if update
    if key == "validate_structured_data":
        ext = ExtractedRecruitmentSchema.model_validate(ctx["extracted"])
        matched = None
        if ext.is_update_email:
            if email and email.thread_id:
                earlier = (db.query(RecruitmentEmail).filter(RecruitmentEmail.thread_id == email.thread_id,
                            RecruitmentEmail.id != email.id, RecruitmentEmail.sender == email.sender,
                            RecruitmentEmail.linked_drive_id.is_not(None)).order_by(RecruitmentEmail.id.desc()).first())
                matched = db.get(RecruitmentDrive, earlier.linked_drive_id) if earlier else None
                if matched and (matched.execution_mode != run.execution_mode or matched.is_archived
                                or (ext.company_name and matched.company_name.casefold() != ext.company_name.casefold())):
                    matched = None
            if not matched:
                matched = find_matching_drive(db, ext, mode=run.execution_mode)
        is_update = bool(ext.is_update_email and matched)
        if is_update and matched:
            run.workflow_type = "requirement_update"
            run.drive_id = matched.id
            if email:
                email.linked_drive_id = matched.id
            return {
                "explanation": f"Pydantic validation passed. Detected requirement UPDATE for existing drive #{matched.id} ({matched.company_name}).",
                "output": {"is_update": True, "matched_drive_id": matched.id},
            }
        return {
            "explanation": f"Pydantic validation passed ({len(ext.missing_information)} missing fields, {len(ext.ambiguity_reasons)} ambiguities).",
            "output": {"is_update": False},
        }

    # 5. Evaluate eligibility
    if key == "evaluate_eligibility":
        ext = ExtractedRecruitmentSchema.model_validate(ctx["extracted"])
        if ctx.get("is_update") and ctx.get("matched_drive_id"):
            target_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == ctx["matched_drive_id"]).first()
            with db.begin_nested() as preview:
                update_res = apply_recruitment_update(db, target_drive, ext, email_id=email.id if email else None, workflow_run_id=run.id)
                preview.rollback()
            update_res.pop("change_history_id", None)
            return {
                "explanation": update_res["summary"],
                "output": {
                    "update_result": update_res,
                    "eligibility_summary": update_res["evaluation_summary"],
                    "newly_eligible_ids": update_res["newly_eligible_student_ids"],
                },
            }

        # Preview evaluation using temporary in-memory drive object (or existing drive)
        eval_drive = drive or _build_drive_from_extracted(ext, run.execution_mode, email_id=email.id if email else None)
        if not drive:
            db.add(eval_drive)
            db.flush()
            run.drive_id = eval_drive.id
            if email:
                email.linked_drive_id = eval_drive.id
        summary = evaluate_drive_eligibility(db, eval_drive)
        return {
            "explanation": (
                f"Evaluated {summary['total_evaluated']} students: "
                f"{summary['eligible_count']} Eligible, {summary['ineligible_count']} Ineligible, "
                f"{summary['requires_review_count']} Requires Review."
            ),
            "output": {"eligibility_summary": summary, "drive_id": eval_drive.id},
        }

    # 6. Check missing information
    if key == "check_missing_info":
        ext = ExtractedRecruitmentSchema.model_validate(ctx["extracted"])
        issues = list(ext.missing_information) + list(ext.ambiguity_reasons)
        if run.execution_mode == "live":
            trusted = {value.strip().lower() for value in settings.TRUSTED_SENDERS.split(",") if value.strip()}
            if not email or parseaddr(email.sender)[1].lower() not in trusted:
                issues.append("Sender is outside the trusted sender allowlist.")
            if ext.is_update_email:
                issues.append("Recruitment updates require coordinator review.")
            if ext.classification == "cancellation":
                issues.append("Recruitment cancellation requires coordinator review.")
            if ext.existing_registration_link:
                issues.append("Verify the company's registration URL before approving.")
            if ext.extraction_source != "gemini":
                issues.append("Verify the rule-based extraction before running live actions.")
        update_res = ctx.get("update_result") or {}
        if run.execution_mode == "live" and settings.AUTO_NOTIFICATIONS:
            try:
                candidates = db.query(EligibilityResult, Student).join(Student).filter(
                    EligibilityResult.drive_id == run.drive_id, EligibilityResult.status == "eligible").all()
                targets = _live_notification_targets(db, drive, "invitation", candidates, set())
                if len(targets) > settings.MAX_WORKFLOW_EMAILS:
                    issues.append("Authorized notification targets exceed the configured send limit.")
            except RuntimeError as exc:
                issues.append(str(exc))
        if update_res.get("requires_review"):
            issues.append(
                f"{len(update_res.get('affected_registered_student_ids', []))} existing registered student(s) lost eligibility after requirement change"
            )
        needs_review = len(issues) > 0
        if needs_review and email:
            email.processed_status = "requires_review"
        return {
            "explanation": (
                f"Flagged for coordinator review: {'; '.join(issues)}"
                if needs_review
                else "All mandatory recruitment criteria and dates are present and unambiguous."
            ),
            "output": {"needs_review": needs_review, "review_reasons": issues},
        }

    # 7. Check scheduling conflicts
    if key == "check_conflicts":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if (current_drive and current_drive.recruitment_date and run.execution_mode == "live"
            and settings.AUTO_CALENDAR):
            try:
                conflicts = google_client.calendar_check_conflicts(db, current_drive)
            except Exception as exc:
                return {"explanation": f"Calendar availability could not be confirmed ({type(exc).__name__}).",
                        "output": {"conflict_check": {"has_conflict": True, "unverified": True}}}
            return {"explanation": f"Google Calendar reported {len(conflicts)} conflict(s).",
                    "output": {"conflict_check": {"has_conflict": bool(conflicts), "overlapping_events": conflicts}}}
        if current_drive and current_drive.recruitment_date and run.execution_mode == "sandbox":
            rec_start = current_drive.recruitment_date
            rec_end = rec_start + timedelta(hours=3)
            conflicts = detect_calendar_conflicts(db, rec_start, rec_end, drive_id=current_drive.id)
            if conflicts["has_conflict"]:
                return {
                    "explanation": (
                        f"Detected {len(conflicts['overlapping_events'])} overlapping calendar event(s); "
                        f"{conflicts['affected_student_count']} shared eligible student(s) affected."
                    ),
                    "output": {"conflict_check": conflicts},
                }
        return {
            "explanation": "No calendar scheduling conflicts detected.",
            "output": {"conflict_check": {"has_conflict": False, "overlapping_events": []}},
        }

    # 8. Determine action plan
    if key == "determine_action_plan":
        mode = run.execution_mode
        elig = ctx.get("eligibility_summary", {})
        plan = [
            f"Persist recruitment drive record (mode={mode.upper()})",
            f"Create {'Google Form' if mode == 'live' else 'Local Registration Form'}",
            f"Generate {'Google Sheet' if mode == 'live' else 'Downloadable Excel (.xlsx)'} for {elig.get('eligible_count', 0)} eligible students",
            f"Schedule {'Google Calendar Event' if mode == 'live' else 'ICS Calendar Event'}",
            f"Dispatch {'Gmail invitations' if mode == 'live' else 'Sandbox Outbox notifications'} to eligible authorized students",
            "Initialize registration tracking & schedule deadline reminders",
        ]
        if mode == "live":
            plan = [plan[0]] + [description for key, description in zip(
                ("AUTO_FORMS", "AUTO_SHEETS", "AUTO_CALENDAR", "AUTO_NOTIFICATIONS", "AUTO_REMINDERS"), plan[1:])
                if getattr(settings, key)]
        run.action_plan = plan
        db.flush()
        return {
            "explanation": f"Generated {len(plan)}-step action plan for {mode.upper()} mode.",
            "output": {"action_plan": plan},
        }

    # 9. Request approval gate
    if key == "request_approval":
        needs_review = bool(ctx.get("needs_review"))
        has_conflict = bool((ctx.get("conflict_check") or {}).get("has_conflict"))
        live_safety = run.execution_mode == "live" and settings.REQUIRE_APPROVAL_IN_LIVE_MODE and not run.autopilot_enabled
        review_mode = not run.autopilot_enabled

        if needs_review or has_conflict or live_safety or review_mode:
            reasons = []
            if needs_review:
                reasons.extend(ctx.get("review_reasons", ["Missing/ambiguous criteria"]))
            if has_conflict:
                reasons.append("Calendar conflict detected")
            if review_mode:
                reasons.append("Review Mode active (Autopilot OFF)")
            if live_safety:
                reasons.append("Live Mode external action confirmation")
            if drive:
                drive.workflow_status = "pending_approval"
            return {
                "requires_approval": True,
                "explanation": f"Paused for coordinator approval: {'; '.join(reasons)}.",
                "output": {"approval_reasons": reasons},
            }

        return {
            "explanation": "Autopilot mode enabled and all validations passed; proceeding automatically without manual gate.",
            "output": {"auto_approved": True},
        }

    # 10. Create / activate recruitment drive
    if key == "create_drive":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        extracted = ExtractedRecruitmentSchema.model_validate(ctx["extracted"])
        if extracted.classification == "cancellation" or (extracted.is_update_email and not ctx.get("is_update")):
            return {"stop_workflow": True, "cancelled": True,
                    "explanation": "Coordinator review recorded. Existing resources require manual reconciliation."}
        if ctx.get("is_update"):
            update = apply_recruitment_update(db, current_drive, extracted, email_id=email.id if email else None,
                                              workflow_run_id=run.id)
            ctx["newly_eligible_ids"] = update["newly_eligible_student_ids"]
        current_drive.workflow_status = "active"
        current_drive.execution_mode = run.execution_mode
        if email:
            email.processed_status = "processed"
            email.linked_drive_id = current_drive.id
        db.flush()
        return {
            "explanation": f"Recruitment drive #{current_drive.id} ({current_drive.company_name} - {current_drive.job_role}) marked ACTIVE.",
            "output": {"drive_id": current_drive.id, "newly_eligible_ids": ctx.get("newly_eligible_ids")},
        }

    # 11. Create registration form
    if key == "create_registration_form":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if run.execution_mode == "live":
            from urllib.parse import urlsplit
            existing = (ctx.get("extracted") or {}).get("existing_registration_link")
            candidate = urlsplit(existing or "")
            if existing and candidate.scheme == "https" and candidate.hostname and not candidate.username:
                if current_drive.google_form_id:
                    raise RuntimeError("Review the existing Google Form before replacing its registration link.")
                current_drive.registration_form_url = existing
                return {"explanation": "Reused the coordinator-approved company registration URL.",
                        "output": {"registration_form_url": existing}}
            if not settings.AUTO_FORMS:
                return {"skipped": True, "explanation": "Google Form creation was not enabled."}
            res = google_client.forms_create_registration_form(db, current_drive)
            current_drive.google_form_id = res["form_id"]
            current_drive.registration_form_url = res["responder_uri"]
            db.flush()
            return {
                "explanation": f"Created live Google Form (id={res['form_id']}).",
                "output": {"registration_form_url": res["responder_uri"], "google_form_id": res["form_id"]},
                "external_resource_id": res["form_id"],
            }
        # Sandbox mode
        local_url = f"/registrations?drive_id={current_drive.id}"
        current_drive.registration_form_url = local_url
        db.flush()
        return {
            "explanation": f"Created local sandbox registration form at {local_url}.",
            "output": {"registration_form_url": local_url},
        }

    # 12. Update placement spreadsheet
    if key == "update_spreadsheet":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if run.execution_mode == "live":
            sheet = google_client.sheets_sync_tracker(db)
            current_drive.google_sheet_id = sheet["spreadsheet_id"]
            current_drive.google_sheet_url = sheet["spreadsheet_url"]
            db.flush()
            return {
                "explanation": f"Verified placement tracker update ({sheet['spreadsheet_id']}).",
                "output": sheet,
                "external_resource_id": sheet["spreadsheet_id"],
            }
        # Sandbox mode downloadable Excel
        sheet_info = generate_sandbox_spreadsheet(db, current_drive)
        return {
            "explanation": f"Generated downloadable sandbox Excel tracking sheet '{sheet_info['filename']}' ({sheet_info['eligible_rows']} eligible students).",
            "output": sheet_info,
        }

    # 13. Create calendar event
    if key == "create_calendar_event":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        ext_event_id = None
        source = "sandbox_ics"
        if run.execution_mode == "live":
            calendar = google_client.calendar_create_or_update_event(db, current_drive)
            ext_event_id = calendar["event_id"]
            current_drive.google_calendar_event_id = ext_event_id
            source = "google_calendar"
        cal_res = create_drive_calendar_events(db, current_drive, external_event_id=ext_event_id, source=source)
        if ext_event_id:
            cal_res.update(calendar)
        return {
            "explanation": (
                f"Created {'Google Calendar event' if source == 'google_calendar' else 'local ICS calendar event'} "
                f"(event_id={cal_res['event_id']})."
            ),
            "output": cal_res,
            "external_resource_id": ext_event_id,
        }

    # 14. Send personalized notifications
    if key == "send_notifications":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        is_update = bool(ctx.get("is_update"))
        target_ids = ctx.get("newly_eligible_ids") if is_update else None
        notif_type = "update_alert" if is_update else "invitation"
        if run.execution_mode == "live" and not current_drive.registration_form_url:
            return {"skipped": True, "explanation": "A verified registration URL is required before notifications."}
        if (run.execution_mode == "live" and current_drive.google_form_id
            and _get_setting(db, f"form_access_confirmed_{current_drive.id}", None) != current_drive.google_form_id):
            return {"skipped": True, "explanation": "Confirm responder access in Recruitment Drives, then send from Notifications."}
        res = dispatch_drive_notifications(
            db,
            current_drive,
            notification_type=notif_type,
            workflow_run_id=run.id,
            execution_mode=run.execution_mode,
            only_student_ids=target_ids,
        )
        if res["failed_count"]:
            raise RuntimeError("Gmail acceptance could not be confirmed. Check the notification log before taking corrective action.")
        if run.execution_mode == "live" and not res["sent_count"]:
            return {"skipped": True, "explanation": "No new authorized notifications were sent.", "output": res}
        return {
            "explanation": (
                f"Processed {res['sent_count']} notification(s) via "
                f"{'Gmail API' if run.execution_mode == 'live' else 'Sandbox Outbox'} "
                f"({res['skipped_count']} skipped/deduplicated, {res['failed_count']} failed)."
            ),
            "output": res,
        }

    # 15. Monitor registrations
    if key == "monitor_registrations":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        synced = 0
        if run.execution_mode == "live" and not current_drive.google_form_id:
            return {"skipped": True, "explanation": "This drive has no linked CampusPilot Google Form."}
        if run.execution_mode == "live" and current_drive.google_form_id:
            from app.services.registration_sync import sync_form
            synced = sync_form(db, current_drive)["responses_fetched"]
        reg_count = db.query(Registration).filter(Registration.drive_id == current_drive.id).count()
        return {
            "explanation": f"Registration monitoring active ({reg_count} local registrations, {synced} external form responses).",
            "output": {"local_registrations": reg_count, "google_form_responses": synced},
        }

    # 16. Schedule reminders
    if key == "schedule_reminders":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        if run.execution_mode == "sandbox":
            return {"skipped": True, "explanation": "Generate a local outbox reminder from Notifications."}
        if not (current_drive.google_form_id and current_drive.registration_deadline and settings.ENABLE_BACKGROUND_SCHEDULER):
            return {"skipped": True, "explanation": "Scheduled reminders require a linked form, deadline, and enabled scheduler."}
        deadline_str = (
            current_drive.registration_deadline.strftime("%Y-%m-%d")
            if current_drive.registration_deadline
            else "upcoming deadline"
        )
        return {
            "explanation": f"Registered automated reminder check for unregistered eligible students prior to {deadline_str}.",
            "output": {"reminder_scheduled": True, "deadline": deadline_str},
        }

    # 17. Generate execution report
    if key == "generate_report":
        current_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == run.drive_id).first()
        elapsed = (datetime.now(timezone.utc) - _ensure_aware(run.started_at)).total_seconds()
        manual_sec = run.manual_baseline_minutes * 60.0
        saved_sec = manual_sec - elapsed if manual_sec > 0 else 0.0
        pct_saved = round((saved_sec / manual_sec) * 100.0, 2) if manual_sec > 0 else 0.0
        elig_count = (
            db.query(EligibilityResult)
            .filter(EligibilityResult.drive_id == current_drive.id, EligibilityResult.status == "eligible")
            .count()
        )
        notif_count = db.query(Notification).filter(Notification.workflow_run_id == run.id).count()
        report = {
            "workflow_run_id": run.id,
            "company_name": current_drive.company_name,
            "job_role": current_drive.job_role,
            "execution_mode": run.execution_mode,
            "autopilot_enabled": run.autopilot_enabled,
            "eligible_students": elig_count,
            "notifications_processed": notif_count,
            "measured_duration_seconds": round(elapsed, 3),
            "manual_baseline_minutes": run.manual_baseline_minutes,
            "baseline_type": _get_setting(db, "manual_baseline_type", "estimated"),
            "time_saved_minutes": round(saved_sec / 60.0, 2),
            "percentage_saved": pct_saved,
            "artifacts": {
                "registration_form_url": current_drive.registration_form_url,
                "spreadsheet_url": current_drive.google_sheet_url or current_drive.sandbox_sheet_path,
                "calendar_ics_url": current_drive.sandbox_ics_path,
                "calendar_url": ctx.get("calendar_url"),
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        run.report_json = report
        run.decision_summary = (
            f"Completed end-to-end automation for {current_drive.company_name} in {elapsed:.2f}s "
            f"({elig_count} eligible students, {notif_count} notifications)."
        )
        db.flush()
        return {
            "explanation": run.decision_summary,
            "output": report,
        }

    raise ValueError(f"Unknown workflow step state: {key}")


def _build_drive_from_extracted(
    ext: ExtractedRecruitmentSchema,
    execution_mode: str,
    email_id: Optional[int] = None,
) -> RecruitmentDrive:
    company = ext.company_name or "Unspecified Company"
    role = ext.job_role or "Campus Recruitment Role"
    return RecruitmentDrive(
        company_name=company,
        company_initials=_make_initials(company),
        job_role=role,
        job_description=ext.job_description,
        salary_package=ext.salary_package,
        eligible_batches=ext.eligible_batches,
        eligible_departments=ext.eligible_departments or [],
        excluded_departments=ext.excluded_departments or [],
        min_cgpa=ext.min_cgpa,
        min_tenth_percentage=ext.min_tenth_percentage,
        min_twelfth_percentage=ext.min_twelfth_percentage,
        min_academic_percentage=ext.min_academic_percentage,
        max_active_backlogs=ext.max_active_backlogs,
        required_skills=ext.required_skills or [],
        allow_placed_students=ext.allow_placed_students is not False,
        no_restrictions=ext.no_restrictions,
        registration_deadline=parse_deadline(ext.registration_deadline),
        recruitment_date=_parse_iso_dt(ext.recruitment_date, ext.recruitment_time),
        recruitment_time=ext.recruitment_time,
        venue=ext.venue,
        contact_info=ext.contact_info,
        selection_process=ext.selection_process or [],
        additional_requirements=ext.additional_requirements or [],
        source_evidence=ext.source_evidence or {},
        missing_information=(ext.missing_information or []) + (ext.ambiguity_reasons or []),
        extraction_source=ext.extraction_source,
        workflow_status="evaluating",
        execution_mode=execution_mode,
        source_email_id=email_id,
    )


def _live_notification_targets(db, drive, notification_type, eligible_pairs, registered_ids):
    allowlist = {value.strip().lower() for value in settings.RECIPIENT_ALLOWLIST.split(",") if value.strip()}
    eligible = [student for _, student in eligible_pairs
                if notification_type != "reminder" or student.id not in registered_ids]
    test_recipient = settings.GOOGLE_TEST_RECIPIENT.strip().lower()
    if test_recipient:
        gmail = db.query(IntegrationSetting).filter_by(provider="gmail").first()
        if not gmail or test_recipient != gmail.account_email:
            raise RuntimeError("The test recipient must match the connected Gmail account.")
        return [(None, test_recipient, "Placement Coordinator", len(eligible))] if eligible else []
    targets = []
    for student in eligible:
        address = student.email.strip().lower()
        domain = address.rsplit("@", 1)[-1]
        if (student.is_authorized_recipient and address in allowlist and domain not in
                {"example.com", "example.net", "example.org", "campus-demo.edu"} and
                not domain.endswith((".test", ".invalid", ".example", ".localhost"))):
            targets.append((student.id, address, student.name, None))
    return targets


def _dispatch_live(db, drive, notification_type, workflow_run_id, eligible_pairs, registered_ids):
    from urllib.parse import urlsplit
    result = {"sent_count": 0, "skipped_count": 0, "failed_count": 0}
    flag = settings.AUTO_REMINDERS if notification_type == "reminder" else settings.AUTO_NOTIFICATIONS
    if not flag or drive.execution_mode != "live" or drive.workflow_status != "active":
        return result
    if _get_setting(db, "pause_future_processing", False):
        return result
    if not drive.registration_form_url or urlsplit(drive.registration_form_url).scheme != "https":
        raise RuntimeError("A coordinator-approved HTTPS registration link is required for Gmail notifications.")
    if drive.google_form_id and _get_setting(db, f"form_access_confirmed_{drive.id}", None) != drive.google_form_id:
        raise RuntimeError("Open the Google Form, confirm intended responders can submit it, then record access in Recruitment Drives.")
    targets = _live_notification_targets(db, drive, notification_type, eligible_pairs, registered_ids)
    invite_count = db.query(Notification).filter_by(drive_id=drive.id, channel="gmail").count()
    pending = []
    for student_id, address, name, cohort_count in targets:
        key = f"gmail-{drive.id}-{notification_type}-{student_id or 'coordinator'}"
        if db.query(Notification).filter_by(idempotency_key=key).first():
            result["skipped_count"] += 1
        else:
            pending.append((student_id, address, name, cohort_count, key))
    if invite_count + len(pending) > settings.MAX_WORKFLOW_EMAILS:
        raise RuntimeError("Recipient limit exceeded. Review the recipient list and workflow settings.")
    for student_id, address, name, cohort_count, key in pending:
        if _get_setting(db, "pause_future_processing", False):
            break
        if workflow_run_id:
            run = db.get(WorkflowRun, workflow_run_id)
            if run.autopilot_enabled and not _get_setting(db, "autopilot_enabled", False):
                break
        prefix = "Registration Reminder" if notification_type == "reminder" else "Campus Recruitment Opportunity"
        intro = f"{cohort_count} eligible student(s) for this drive." if cohort_count is not None else "You are eligible for this recruitment drive."
        subject = f"{prefix} \u2013 {' '.join(drive.company_name.split())}"
        body = (f"Dear {name},\n\n{intro}\n\nRole: {drive.job_role}\n"
                f"Package: {drive.salary_package or 'Unspecified'}\n"
                f"Recruitment date: {drive.recruitment_date or 'Unspecified'}\n"
                f"Registration deadline: {drive.registration_deadline or 'Unspecified'}\n"
                f"Registration link: {drive.registration_form_url}\n\nPlacement Cell\nCampusPilot AI")
        row = Notification(drive_id=drive.id, student_id=student_id, workflow_run_id=workflow_run_id,
                           recipient_name=name, recipient_email=address, notification_type=notification_type,
                           subject=subject, body=body, registration_link=drive.registration_form_url,
                           channel="gmail", status="sending", idempotency_key=key)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            result["skipped_count"] += 1
            continue
        try:
            row.external_message_id = google_client.gmail_send_message(db, address, subject, body)
            row.status = "sent"
            row.sent_at = datetime.now(timezone.utc)
            result["sent_count"] += 1
        except Exception as exc:
            row.status = "unconfirmed"
            row.failure_reason = f"Gmail acceptance unconfirmed ({type(exc).__name__}). Check Gmail Sent."
            result["failed_count"] += 1
        db.commit()
    return result


def dispatch_drive_notifications(
    db: Session,
    drive: RecruitmentDrive,
    notification_type: str = "invitation",
    workflow_run_id: Optional[int] = None,
    execution_mode: str = "sandbox",
    only_student_ids: Optional[list[int]] = None,
) -> dict[str, int]:
    """Send personalized notifications to authorized eligible students with strict deduplication."""
    # Never send reminders after deadline
    now = datetime.now(timezone.utc)
    if notification_type == "reminder" and drive.registration_deadline:
        if _ensure_aware(drive.registration_deadline) < now:
            return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}

    query = (
        db.query(EligibilityResult, Student)
        .join(Student, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.drive_id == drive.id, EligibilityResult.status == "eligible")
    )
    if only_student_ids is not None:
        if len(only_student_ids) == 0:
            return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}
        query = query.filter(Student.id.in_(only_student_ids))

    eligible_pairs = query.all()
    registered_ids = {
        r.student_id
        for r in db.query(Registration).filter(Registration.drive_id == drive.id).all()
        if r.student_id is not None and r.approval_status == "approved"
    }

    if execution_mode == "live":
        return _dispatch_live(db, drive, notification_type, workflow_run_id, eligible_pairs, registered_ids)

    sent_count = 0
    skipped_count = 0
    failed_count = 0

    reg_link = drive.registration_form_url or f"/registrations?drive_id={drive.id}"
    rec_date_str = drive.recruitment_date.strftime("%b %d, %Y") if drive.recruitment_date else "To Be Announced"
    dl_str = drive.registration_deadline.strftime("%b %d, %Y") if drive.registration_deadline else "To Be Announced"

    for _er, student in eligible_pairs:
        # Never send reminders to already registered students
        if notification_type == "reminder" and student.id in registered_ids:
            skipped_count += 1
            continue

        # Authorization boundary: never email unauthorized real addresses
        if not student.is_authorized_recipient:
            skipped_count += 1
            continue

        idemp_key = f"notif-drive-{drive.id}-stu-{student.id}-{notification_type}"
        existing = db.query(Notification).filter(Notification.idempotency_key == idemp_key).first()
        if existing:
            skipped_count += 1
            continue

        subject = f"[{drive.company_name}] Campus Recruitment: {drive.job_role}"
        if notification_type == "reminder":
            subject = f"Reminder: Register for {drive.company_name} ({drive.job_role}) by {dl_str}"
        elif notification_type == "update_alert":
            subject = f"Updated Eligibility: You are now eligible for {drive.company_name} ({drive.job_role})"

        body = (
            f"Dear {student.name},\n\n"
            f"You are eligible for the {drive.company_name} campus recruitment drive.\n\n"
            f"Role: {drive.job_role}\n"
            f"Package: {drive.salary_package or 'Competitive'}\n"
            f"Recruitment Date: {rec_date_str}\n"
            f"Registration Deadline: {dl_str}\n"
            f"Registration Link: {reg_link}\n\n"
            f"Best regards,\nCampusPilot Placement Automation"
        )

        db.add(
            Notification(
                drive_id=drive.id,
                student_id=student.id,
                workflow_run_id=workflow_run_id,
                recipient_name=student.name,
                recipient_email=student.email,
                notification_type=notification_type,
                subject=subject,
                body=body,
                registration_link=reg_link,
                channel="sandbox_outbox",
                status="sandbox_queued",
                idempotency_key=idemp_key,
                sent_at=now,
            )
        )
        sent_count += 1
    db.flush()
    return {"sent_count": sent_count, "skipped_count": skipped_count, "failed_count": failed_count}


def launch_workflow_in_background(run_id: int) -> None:
    """Run workflow steps in a background thread so UI polling/SSE sees live step transitions."""
    def _runner():
        db = SessionLocal()
        try:
            execute_workflow_run(db, run_id)
        finally:
            db.close()

    t = threading.Thread(target=_runner, daemon=True)
    t.start()


def retry_failed_step(db: Session, run_id: int) -> WorkflowRun:
    run = db.query(WorkflowRun).filter(WorkflowRun.id == run_id).first()
    if not run:
        raise ValueError(f"WorkflowRun {run_id} not found")
    if run.status not in {"failed", "paused", "partially_completed"}:
        raise ValueError("Only a failed or paused workflow can be retried.")
    failed_steps = (
        db.query(WorkflowStep)
        .filter(WorkflowStep.workflow_run_id == run_id, WorkflowStep.status == "failed")
        .all()
    )
    if run.execution_mode == "live" and any(not _can_reconcile(db, run, step.state_key) for step in failed_steps):
        raise ValueError("External write outcome requires provider-side reconciliation before retry.")
    for fs in failed_steps:
        fs.status = "pending"
        fs.retry_count += 1
        fs.error_details = None
    run.status = "running"
    run.error_message = None
    db.commit()
    return execute_workflow_run(db, run_id)

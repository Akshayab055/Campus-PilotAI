"""Scoped Gmail ingestion shared by the scheduler and the coordinator sync button."""
from datetime import datetime, timedelta, timezone
from threading import Lock

from app.agents.workflow_engine import create_workflow_run, execute_workflow_run
from app.integrations.google_client import gmail_fetch_recruitment_emails
from app.models import AppSetting, AuditLog, RecruitmentEmail, WorkflowRun
from app.routes.auth_dashboard import _get_setting, _set_setting
from app.utils.security import compute_content_hash


poll_lock = Lock()


def sync_gmail(db, automatic: bool):
    if not poll_lock.acquire(blocking=False):
        raise RuntimeError("A Gmail sync is already running.")
    try:
        if automatic and (_get_setting(db, "execution_mode", "sandbox") != "live"
                          or not _get_setting(db, "autopilot_enabled", False)
                          or _get_setting(db, "pause_future_processing", False)
                          or not _get_setting(db, "gmail_since", None)):
            return None
        now = datetime.now(timezone.utc)
        cutoff = _get_setting(db, "gmail_since", None)
        since = datetime.fromisoformat(cutoff) if cutoff else now - timedelta(days=1)
        fetched = gmail_fetch_recruitment_emails(db, since)
        added = 0
        for item in fetched:
            digest = compute_content_hash(item["sender"], item["subject"], item["body"])
            if db.query(RecruitmentEmail).filter_by(content_hash=digest).first():
                continue
            db.add(RecruitmentEmail(**item, content_hash=digest, source="gmail"))
            db.flush()
            added += 1
        _set_setting(db, "gmail_last_sync", now.isoformat())
        _set_setting(db, "gmail_sync_error", None)
        db.add(AuditLog(actor="Gmail listener", action="Synchronized scoped Gmail messages",
                        tool_used="fetch_recruitment_emails", execution_status="success",
                        decision_explanation=f"{added} new recruitment email candidates"))
        db.commit()
        if automatic:
            pending = db.query(RecruitmentEmail).filter(
                RecruitmentEmail.source == "gmail", RecruitmentEmail.received_at >= since,
                ~RecruitmentEmail.id.in_(db.query(WorkflowRun.email_id).filter(WorkflowRun.email_id.is_not(None))),
            ).order_by(RecruitmentEmail.received_at).all()
            for email in pending:
                if not _get_setting(db, "autopilot_enabled", False) or _get_setting(db, "pause_future_processing", False):
                    break
                run = create_workflow_run(db, email_id=email.id, execution_mode="live", autopilot=True)
                execute_workflow_run(db, run.id)
        return {"fetched": len(fetched), "added": added, "skipped_duplicates": len(fetched) - added}
    except Exception as exc:
        db.rollback()
        message = str(exc) if isinstance(exc, RuntimeError) else f"Gmail sync failed ({type(exc).__name__})."
        _set_setting(db, "gmail_sync_error", message)
        db.add(AuditLog(actor="Gmail listener", action="Gmail sync failed", tool_used="fetch_recruitment_emails",
                        execution_status="failed", decision_explanation=message))
        db.commit()
        raise RuntimeError(message) from exc
    finally:
        poll_lock.release()

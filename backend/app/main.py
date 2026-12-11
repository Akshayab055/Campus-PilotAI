"""CampusPilot AI FastAPI entrypoint with DB init, CORS, Swagger docs, and APScheduler."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agents.workflow_engine import dispatch_drive_notifications, execute_workflow_run, workflow_lock
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import AppSetting, AuditLog, RecruitmentDrive, WorkflowRun
from app.routes import (
    agent_workflows,
    auth_dashboard,
    emails_recruitment,
    operations,
    students,
)
from app.services.seed_service import initialize_database
from app.services.gmail_monitor import sync_gmail
from sqlalchemy import inspect, text
from app.services.registration_sync import sync_form
from app.integrations.google_client import sheets_sync_tracker


def _scheduled_gmail_job() -> None:
    with SessionLocal() as db:
        try:
            sync_gmail(db, automatic=True)
        except RuntimeError:
            # The monitor persists the error for the coordinator.
            return


scheduler = BackgroundScheduler()


def _scheduled_reminder_job() -> None:
    """Periodic job that dispatches deadline reminders only for active drives with future deadlines."""
    db = SessionLocal()
    try:
        paused_row = db.query(AppSetting).filter(AppSetting.key == "pause_future_processing").first()
        if paused_row and paused_row.value_json:
            return
        mode_row = db.query(AppSetting).filter(AppSetting.key == "execution_mode").first()
        mode = mode_row.value_json if mode_row else settings.DEFAULT_EXECUTION_MODE
        if mode != "live" or not settings.AUTO_REMINDERS or not auth_dashboard._get_setting(db, "autopilot_enabled", False):
            return

        now = datetime.now(timezone.utc)
        active_drives = (
            db.query(RecruitmentDrive)
            .filter(
                RecruitmentDrive.is_archived == False,
                RecruitmentDrive.workflow_status == "active",
                RecruitmentDrive.execution_mode == "live",
                RecruitmentDrive.registration_deadline != None,
            )
            .all()
        )
        for d in active_drives:
            dl = d.registration_deadline
            if dl.tzinfo is None:
                dl = dl.replace(tzinfo=timezone.utc)
            hours_left = (dl - now).total_seconds() / 3600.0
            if 0 < hours_left <= 48 and d.google_form_id:
                with workflow_lock:
                    sync_form(db, d)
                    dispatch_drive_notifications(db, d, notification_type="reminder", execution_mode=mode)
        db.commit()
    except Exception as exc:
        db.rollback()
        db.add(AuditLog(actor="Scheduler", action="Reminder check failed", tool_used="send_registration_reminder",
                        execution_status="failed", decision_explanation=type(exc).__name__))
        db.commit()
    finally:
        db.close()


def _scheduled_registration_job() -> None:
    with SessionLocal() as db, workflow_lock:
        if (auth_dashboard._get_setting(db, "execution_mode", "sandbox") != "live"
            or not auth_dashboard._get_setting(db, "autopilot_enabled", False)
            or auth_dashboard._get_setting(db, "pause_future_processing", False)):
            return
        drives = db.query(RecruitmentDrive).filter(RecruitmentDrive.google_form_id.is_not(None),
                                                     RecruitmentDrive.execution_mode == "live",
                                                     RecruitmentDrive.workflow_status == "active").all()
        changed = False
        for drive in drives:
            try:
                result = sync_form(db, drive)
                changed |= bool(result["registered"] or result["requires_review"])
            except Exception as exc:
                db.rollback()
                db.add(AuditLog(actor="Scheduler", action="Forms response sync failed",
                                tool_used="fetch_registration_responses", execution_status="failed",
                                decision_explanation=type(exc).__name__))
                db.commit()
        if changed and settings.AUTO_SHEETS:
            try:
                sheets_sync_tracker(db)
            except Exception as exc:
                db.rollback()
                db.add(AuditLog(actor="Scheduler", action="Tracker refresh failed", tool_used="update_placement_sheet",
                                execution_status="failed", decision_explanation=type(exc).__name__))
                db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if "thread_id" not in {column["name"] for column in inspect(engine).get_columns("recruitment_emails")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE recruitment_emails ADD COLUMN thread_id VARCHAR(255)"))
            connection.execute(text("CREATE INDEX ix_recruitment_emails_thread_id ON recruitment_emails (thread_id)"))
    if "approval_status" not in {column["name"] for column in inspect(engine).get_columns("registrations")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE registrations ADD COLUMN approval_status VARCHAR(32) DEFAULT 'approved' NOT NULL"))
    db = SessionLocal()
    try:
        initialize_database(db, write_samples=True)
    finally:
        db.close()

    if settings.ENABLE_BACKGROUND_SCHEDULER and not scheduler.running:
        scheduler.add_job(_scheduled_reminder_job, "interval", minutes=15, id="deadline_reminders", replace_existing=True)
        scheduler.add_job(_scheduled_gmail_job, "interval", seconds=settings.GMAIL_POLL_INTERVAL_SECONDS,
                          id="gmail_poll", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=30)
        scheduler.add_job(_scheduled_registration_job, "interval", seconds=settings.REGISTRATION_SYNC_INTERVAL_SECONDS,
                          id="registration_sync", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=30)
        def resume_interrupted():
            with SessionLocal() as recovery:
                for run in recovery.query(WorkflowRun).filter(WorkflowRun.status.in_(["pending", "running"])).all():
                    execute_workflow_run(recovery, run.id)
        scheduler.add_job(resume_interrupted, id="recover_workflows")
        scheduler.start()

    yield

    if scheduler.running:
        scheduler.shutdown(wait=True)


app = FastAPI(
    title="CampusPilot AI API",
    description="Autonomous Multi-Application Agent for Intelligent Campus Recruitment Workflow Automation",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_dashboard.router)
app.include_router(students.router, dependencies=[Depends(auth_dashboard.require_coordinator)])
app.include_router(emails_recruitment.router, dependencies=[Depends(auth_dashboard.require_coordinator)])
app.include_router(agent_workflows.router, dependencies=[Depends(auth_dashboard.require_coordinator)])
app.include_router(operations.router, dependencies=[Depends(auth_dashboard.require_coordinator)])


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "gemini_configured": settings.gemini_configured,
        "google_oauth_configured": settings.google_oauth_configured,
    }

"""SQLAlchemy ORM models for CampusPilot AI."""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), default="coordinator", nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    student_code = Column(String(64), unique=True, nullable=False, index=True)
    reg_number = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    department = Column(String(64), nullable=False, index=True)
    graduation_year = Column(Integer, nullable=False, index=True)
    cgpa = Column(Float, nullable=True)
    tenth_percentage = Column(Float, nullable=True)
    twelfth_percentage = Column(Float, nullable=True)
    active_backlogs = Column(Integer, default=0, nullable=False)
    skills = Column(JSON, default=list, nullable=False)
    placement_status = Column(String(32), default="unplaced", nullable=False, index=True)
    placed_company = Column(String(255), nullable=True)
    registration_status = Column(String(32), default="not_registered", nullable=False)
    is_authorized_recipient = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    eligibility_results = relationship(
        "EligibilityResult", back_populates="student", cascade="all, delete-orphan"
    )
    registrations = relationship("Registration", back_populates="student")
    notifications = relationship("Notification", back_populates="student")


class RecruitmentEmail(Base):
    __tablename__ = "recruitment_emails"

    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(String(255), unique=True, nullable=False, index=True)
    thread_id = Column(String(255), nullable=True, index=True)
    content_hash = Column(String(128), unique=True, nullable=False, index=True)
    sender = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    received_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    source = Column(String(32), default="sample", nullable=False)  # gmail | manual | sample
    is_recruitment = Column(Boolean, default=True, nullable=False)
    processed_status = Column(
        String(32), default="unprocessed", nullable=False, index=True
    )  # unprocessed | processing | processed | failed | requires_review | duplicate_skipped
    extracted_data = Column(JSON, nullable=True)
    extraction_source = Column(String(64), nullable=True)  # gemini | rule_based_fallback
    extraction_confidence = Column(Float, nullable=True)
    validation_status = Column(String(32), nullable=True)  # valid | needs_review | invalid
    missing_fields = Column(JSON, default=list, nullable=False)
    linked_drive_id = Column(Integer, ForeignKey("recruitment_drives.id"), nullable=True)
    is_update_email = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    linked_drive = relationship("RecruitmentDrive", foreign_keys=[linked_drive_id])


class RecruitmentDrive(Base):
    __tablename__ = "recruitment_drives"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    company_initials = Column(String(10), nullable=False)
    job_role = Column(String(255), nullable=False)
    job_description = Column(Text, nullable=True)
    salary_package = Column(String(128), nullable=True)
    eligible_batches = Column(JSON, default=list, nullable=False)
    eligible_departments = Column(JSON, default=list, nullable=False)
    excluded_departments = Column(JSON, default=list, nullable=False)
    min_cgpa = Column(Float, nullable=True)
    min_tenth_percentage = Column(Float, nullable=True)
    min_twelfth_percentage = Column(Float, nullable=True)
    min_academic_percentage = Column(Float, nullable=True)
    max_active_backlogs = Column(Integer, nullable=True)
    required_skills = Column(JSON, default=list, nullable=False)
    allow_placed_students = Column(Boolean, default=False, nullable=False)
    no_restrictions = Column(Boolean, default=False, nullable=False)
    registration_deadline = Column(DateTime(timezone=True), nullable=True)
    recruitment_date = Column(DateTime(timezone=True), nullable=True)
    recruitment_time = Column(String(64), nullable=True)
    venue = Column(String(255), nullable=True)
    contact_info = Column(String(255), nullable=True)
    selection_process = Column(JSON, default=list, nullable=False)
    additional_requirements = Column(JSON, default=list, nullable=False)
    source_evidence = Column(JSON, default=dict, nullable=False)
    missing_information = Column(JSON, default=list, nullable=False)
    extraction_source = Column(String(64), default="manual", nullable=False)
    workflow_status = Column(String(32), default="draft", nullable=False, index=True)
    execution_mode = Column(String(32), default="sandbox", nullable=False)
    registration_form_url = Column(String(500), nullable=True)
    google_form_id = Column(String(255), nullable=True)
    google_sheet_id = Column(String(255), nullable=True)
    google_sheet_url = Column(String(500), nullable=True)
    sandbox_sheet_path = Column(String(500), nullable=True)
    google_calendar_event_id = Column(String(255), nullable=True)
    sandbox_ics_path = Column(String(500), nullable=True)
    is_archived = Column(Boolean, default=False, nullable=False)
    source_email_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    eligibility_results = relationship(
        "EligibilityResult", back_populates="drive", cascade="all, delete-orphan"
    )
    registrations = relationship(
        "Registration", back_populates="drive", cascade="all, delete-orphan"
    )
    workflow_runs = relationship("WorkflowRun", back_populates="drive")
    notifications = relationship("Notification", back_populates="drive")
    calendar_events = relationship("CalendarEvent", back_populates="drive")
    change_history = relationship(
        "RecruitmentChangeHistory", back_populates="drive", cascade="all, delete-orphan"
    )


class EligibilityResult(Base):
    __tablename__ = "eligibility_results"
    __table_args__ = (
        UniqueConstraint("drive_id", "student_id", name="uq_eligibility_drive_student"),
    )

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, index=True)  # eligible | ineligible | requires_review
    passed_criteria = Column(JSON, default=list, nullable=False)
    failed_criteria = Column(JSON, default=list, nullable=False)
    missing_information = Column(JSON, default=list, nullable=False)
    explanation = Column(Text, nullable=False)
    evaluated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="eligibility_results")
    student = relationship("Student", back_populates="eligibility_results")


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("drive_id", "reg_number", name="uq_registration_drive_regno"),
    )

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True)
    student_name = Column(String(255), nullable=False)
    reg_number = Column(String(64), nullable=False)
    email = Column(String(255), nullable=False)
    department = Column(String(64), nullable=False)
    cgpa = Column(Float, nullable=True)
    confirmed_participation = Column(Boolean, default=True, nullable=False)
    source = Column(String(32), default="local_form", nullable=False)  # local_form | google_forms | manual
    external_response_id = Column(String(255), nullable=True)
    approval_status = Column(String(32), nullable=False, default="approved")
    registered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="registrations")
    student = relationship("Student", back_populates="registrations")


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="SET NULL"), nullable=True, index=True)
    email_id = Column(Integer, ForeignKey("recruitment_emails.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_type = Column(String(64), default="new_recruitment", nullable=False)
    execution_mode = Column(String(32), default="sandbox", nullable=False)
    autopilot_enabled = Column(Boolean, default=False, nullable=False)
    status = Column(
        String(32), default="pending", nullable=False, index=True
    )  # pending | running | waiting_approval | completed | partially_completed | failed | paused | cancelled
    current_step_index = Column(Integer, default=0, nullable=False)
    current_step_name = Column(String(128), default="Initialize", nullable=False)
    progress_percentage = Column(Float, default=0.0, nullable=False)
    action_plan = Column(JSON, default=list, nullable=False)
    decision_summary = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Float, nullable=True)
    manual_baseline_minutes = Column(Float, default=45.0, nullable=False)
    error_message = Column(Text, nullable=True)
    report_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="workflow_runs")
    steps = relationship(
        "WorkflowStep",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
        order_by="WorkflowStep.step_order",
    )


class WorkflowStep(Base):
    __tablename__ = "workflow_steps"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    step_order = Column(Integer, nullable=False)
    state_key = Column(String(64), nullable=False)
    label = Column(String(128), nullable=False)
    tool_name = Column(String(128), nullable=False)
    status = Column(
        String(32), default="pending", nullable=False
    )  # pending | running | completed | failed | requires_approval | skipped
    idempotency_key = Column(String(255), unique=True, nullable=False)
    decision_explanation = Column(Text, nullable=True)
    input_payload = Column(JSON, nullable=True)
    output_payload = Column(JSON, nullable=True)
    error_details = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    workflow_run = relationship("WorkflowRun", back_populates="steps")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True)
    recipient_name = Column(String(255), nullable=False)
    recipient_email = Column(String(255), nullable=False, index=True)
    notification_type = Column(String(32), default="invitation", nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    registration_link = Column(String(500), nullable=True)
    channel = Column(String(32), default="sandbox_outbox", nullable=False)  # gmail | sandbox_outbox
    status = Column(String(32), default="sandbox_queued", nullable=False, index=True)
    idempotency_key = Column(String(255), unique=True, nullable=False)
    external_message_id = Column(String(255), nullable=True)
    failure_reason = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="notifications")
    student = relationship("Student", back_populates="notifications")


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    event_type = Column(String(64), nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=False, index=True)
    end_time = Column(DateTime(timezone=True), nullable=False)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    source = Column(String(32), default="sandbox_ics", nullable=False)  # google_calendar | sandbox_ics
    external_event_id = Column(String(255), nullable=True)
    ics_file_path = Column(String(500), nullable=True)
    has_conflict = Column(Boolean, default=False, nullable=False)
    conflict_details = Column(JSON, nullable=True)
    approval_status = Column(String(32), default="approved", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="calendar_events")


class IntegrationSetting(Base):
    __tablename__ = "integration_settings"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(64), unique=True, nullable=False, index=True)
    display_name = Column(String(128), nullable=False)
    is_connected = Column(Boolean, default=False, nullable=False)
    status = Column(String(32), default="disconnected", nullable=False)
    account_email = Column(String(255), nullable=True)
    scopes = Column(JSON, default=list, nullable=False)
    token_data_encrypted = Column(Text, nullable=True)
    last_tested_at = Column(DateTime(timezone=True), nullable=True)
    last_operation_at = Column(DateTime(timezone=True), nullable=True)
    last_operation_summary = Column(String(500), nullable=True)
    last_error = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class OAuthCredentials(Base):
    __tablename__ = "oauth_credentials"

    provider = Column(String(32), primary_key=True)
    account_email = Column(String(255), nullable=False)
    encrypted_payload = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ExternalOperation(Base):
    __tablename__ = "external_operations"

    id = Column(Integer, primary_key=True)
    step_id = Column(Integer, ForeignKey("workflow_steps.id", ondelete="CASCADE"), unique=True, nullable=False)
    operation = Column(String(80), nullable=False)
    status = Column(String(32), nullable=False)
    attempt_count = Column(Integer, default=0, nullable=False)
    resource_id = Column(String(255), nullable=True)
    evidence = Column(JSON, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    actor = Column(String(128), default="CampusPilot Agent", nullable=False)
    action = Column(String(255), nullable=False, index=True)
    tool_used = Column(String(128), nullable=False)
    execution_status = Column(String(32), nullable=False, index=True)
    duration_ms = Column(Integer, nullable=True)
    decision_explanation = Column(Text, nullable=False)
    error_details = Column(Text, nullable=True)
    external_resource_id = Column(String(255), nullable=True)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class RecruitmentChangeHistory(Base):
    __tablename__ = "recruitment_change_history"

    id = Column(Integer, primary_key=True, index=True)
    drive_id = Column(Integer, ForeignKey("recruitment_drives.id", ondelete="CASCADE"), nullable=False, index=True)
    email_id = Column(Integer, ForeignKey("recruitment_emails.id", ondelete="SET NULL"), nullable=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True)
    field_changes = Column(JSON, default=list, nullable=False)
    newly_eligible_student_ids = Column(JSON, default=list, nullable=False)
    no_longer_eligible_student_ids = Column(JSON, default=list, nullable=False)
    affected_registered_student_ids = Column(JSON, default=list, nullable=False)
    requires_review = Column(Boolean, default=False, nullable=False)
    review_status = Column(String(32), default="auto_applied", nullable=False)
    summary = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    drive = relationship("RecruitmentDrive", back_populates="change_history")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String(128), primary_key=True)
    value_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

"""Pydantic request and response schemas for CampusPilot AI."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


DEPARTMENTS = ["CSE", "IT", "AI&DS", "AI&ML", "ECE", "EEE", "Mechanical", "Civil"]


class ExtractedRecruitmentSchema(BaseModel):
    """Structured output schema validated after Gemini or rule-based extraction."""
    model_config = ConfigDict(extra="forbid", strict=True)

    is_recruitment: bool = True
    is_update_email: bool = False
    classification: Literal["announcement", "requirements_update", "schedule_update", "cancellation", "non_recruitment", "ambiguous"] = "ambiguous"
    existing_registration_link: Optional[str] = None
    registration_instructions: Optional[str] = None
    company_name: Optional[str] = None
    job_role: Optional[str] = None
    job_description: Optional[str] = None
    salary_package: Optional[str] = None
    eligible_batches: list[int] = Field(default_factory=list)
    eligible_departments: list[str] = Field(default_factory=list)
    excluded_departments: list[str] = Field(default_factory=list)
    min_cgpa: Optional[float] = None
    min_tenth_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    min_twelfth_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    min_academic_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    max_active_backlogs: Optional[int] = Field(default=None, ge=0)
    required_skills: list[str] = Field(default_factory=list)
    allow_placed_students: Optional[bool] = None
    no_restrictions: bool = False
    registration_deadline: Optional[str] = None
    recruitment_date: Optional[str] = None
    recruitment_time: Optional[str] = None
    venue: Optional[str] = None
    contact_info: Optional[str] = None
    selection_process: list[str] = Field(default_factory=list)
    additional_requirements: list[str] = Field(default_factory=list)
    source_evidence: dict[str, str] = Field(default_factory=dict)
    missing_information: list[str] = Field(default_factory=list)
    extraction_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    validation_status: Literal["valid", "needs_review", "invalid"] = "needs_review"
    extraction_source: Literal["gemini", "rule_based_fallback"] = "rule_based_fallback"
    ambiguity_reasons: list[str] = Field(default_factory=list)

    @field_validator("min_cgpa")
    @classmethod
    def check_cgpa(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and (v < 0 or v > 10):
            raise ValueError("min_cgpa must be between 0 and 10")
        return v


class StudentCreate(BaseModel):
    student_code: Optional[str] = None
    reg_number: str = Field(..., min_length=3, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    email: str = Field(..., min_length=5, max_length=255)
    department: str
    graduation_year: int = Field(..., ge=2020, le=2035)
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    tenth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    twelfth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: int = Field(default=0, ge=0, le=30)
    skills: list[str] = Field(default_factory=list)
    placement_status: Literal["unplaced", "placed", "opted_out"] = "unplaced"
    placed_company: Optional[str] = None
    is_authorized_recipient: bool = True


class StudentUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    department: Optional[str] = None
    graduation_year: Optional[int] = None
    cgpa: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    tenth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    twelfth_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    active_backlogs: Optional[int] = Field(default=None, ge=0, le=30)
    skills: Optional[list[str]] = None
    placement_status: Optional[Literal["unplaced", "placed", "opted_out"]] = None
    placed_company: Optional[str] = None
    registration_status: Optional[str] = None
    is_authorized_recipient: Optional[bool] = None


class EmailIngestRequest(BaseModel):
    sender: str = Field(..., min_length=3)
    subject: str = Field(..., min_length=2)
    body: str = Field(..., min_length=10)
    message_id: Optional[str] = None
    source: Literal["manual", "sample"] = "manual"


class ProcessEmailRequest(BaseModel):
    email_id: Optional[int] = None
    sender: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    run_agent: bool = False
    autopilot: Optional[bool] = None


class DriveCreateRequest(BaseModel):
    company_name: str
    job_role: str
    job_description: Optional[str] = None
    salary_package: Optional[str] = None
    eligible_batches: list[int] = Field(default_factory=lambda: [2027])
    eligible_departments: list[str] = Field(default_factory=list)
    excluded_departments: list[str] = Field(default_factory=list)
    min_cgpa: Optional[float] = None
    min_tenth_percentage: Optional[float] = None
    min_twelfth_percentage: Optional[float] = None
    min_academic_percentage: Optional[float] = None
    max_active_backlogs: Optional[int] = None
    required_skills: list[str] = Field(default_factory=list)
    allow_placed_students: bool = False
    no_restrictions: bool = False
    registration_deadline: Optional[str] = None
    recruitment_date: Optional[str] = None
    recruitment_time: Optional[str] = None
    venue: Optional[str] = None
    contact_info: Optional[str] = None
    selection_process: list[str] = Field(default_factory=list)
    additional_requirements: list[str] = Field(default_factory=list)


class DriveUpdateRequest(BaseModel):
    company_name: Optional[str] = None
    job_role: Optional[str] = None
    job_description: Optional[str] = None
    salary_package: Optional[str] = None
    eligible_batches: Optional[list[int]] = None
    eligible_departments: Optional[list[str]] = None
    excluded_departments: Optional[list[str]] = None
    min_cgpa: Optional[float] = None
    min_tenth_percentage: Optional[float] = None
    min_twelfth_percentage: Optional[float] = None
    min_academic_percentage: Optional[float] = None
    max_active_backlogs: Optional[int] = None
    required_skills: Optional[list[str]] = None
    allow_placed_students: Optional[bool] = None
    no_restrictions: Optional[bool] = None
    registration_deadline: Optional[str] = None
    recruitment_date: Optional[str] = None
    recruitment_time: Optional[str] = None
    venue: Optional[str] = None
    contact_info: Optional[str] = None
    workflow_status: Optional[str] = None
    is_archived: Optional[bool] = None


class AgentRunRequest(BaseModel):
    email_id: Optional[int] = None
    drive_id: Optional[int] = None
    execution_mode: Optional[Literal["sandbox", "live"]] = None
    autopilot: Optional[bool] = None
    is_demo: bool = False
    override_requirements: Optional[dict[str, Any]] = None


class AgentApprovalRequest(BaseModel):
    workflow_run_id: int
    notes: Optional[str] = None
    updated_requirements: Optional[dict[str, Any]] = None


class AgentRejectRequest(BaseModel):
    workflow_run_id: int
    reason: str = "Rejected by placement coordinator"


class RegistrationCreateRequest(BaseModel):
    drive_id: int
    student_name: str
    reg_number: str
    email: str
    department: str
    cgpa: Optional[float] = None
    confirmed_participation: bool = True


class NotificationSendRequest(BaseModel):
    drive_id: int
    notification_type: Literal["invitation", "reminder", "update_alert"] = "invitation"
    student_ids: Optional[list[int]] = None


class CalendarEventCreate(BaseModel):
    drive_id: Optional[int] = None
    title: str
    event_type: Literal["recruitment_drive", "registration_deadline", "assessment", "interview", "reminder"] = "recruitment_drive"
    start_time: datetime
    end_time: datetime
    location: Optional[str] = None
    description: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    execution_mode: Optional[Literal["sandbox", "live"]] = None
    autopilot_enabled: Optional[bool] = None
    manual_completion_minutes: Optional[float] = Field(default=None, ge=0, le=600)
    manual_baseline_type: Optional[Literal["estimated", "measured"]] = None
    coordinator_name: Optional[str] = None
    pause_future_processing: Optional[bool] = None


class LoginRequest(BaseModel):
    email: str
    password: str

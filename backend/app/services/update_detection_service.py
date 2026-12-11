"""Automatic recruitment update detection, diffing, and eligibility recalculation."""
from __future__ import annotations

from datetime import datetime, time, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from zoneinfo import ZoneInfo
from app.config import settings

from app.models import (
    EligibilityResult,
    RecruitmentChangeHistory,
    RecruitmentDrive,
    Registration,
)
from app.models.schemas import ExtractedRecruitmentSchema
from app.services.eligibility_service import evaluate_drive_eligibility


def _parse_iso_dt(value: Optional[str], time_str: Optional[str] = None) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(settings.APP_TIMEZONE) if time_str or len(value) > 10 else timezone.utc)
        if time_str and dt.hour == 0 and dt.minute == 0:
            # Parse '10:30 AM' or '09:30'
            import re
            m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", time_str.strip(), re.IGNORECASE)
            if m:
                hr = int(m.group(1))
                mn = int(m.group(2))
                ampm = (m.group(3) or "").upper()
                if ampm == "PM" and hr < 12:
                    hr += 12
                elif ampm == "AM" and hr == 12:
                    hr = 0
                dt = dt.replace(hour=hr, minute=mn)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def parse_deadline(value: Optional[str]) -> Optional[datetime]:
    deadline = _parse_iso_dt(value)
    if deadline and value and len(value) == 10:
        return datetime.combine(deadline.date(), time.max, ZoneInfo(settings.APP_TIMEZONE)).astimezone(timezone.utc)
    return deadline


def find_matching_drive(db: Session, extracted: ExtractedRecruitmentSchema, mode: str = "sandbox") -> Optional[RecruitmentDrive]:
    """Match only a unique drive in the same execution mode."""
    if not extracted.company_name:
        return None
    company = extracted.company_name.strip().casefold()
    role = (extracted.job_role or "").strip().casefold()
    candidates = db.query(RecruitmentDrive).filter_by(is_archived=False, execution_mode=mode).all()
    matches = [drive for drive in candidates if drive.company_name.strip().casefold() == company
               and (not role or drive.job_role.strip().casefold() == role)]
    return matches[0] if len(matches) == 1 else None


def apply_recruitment_update(
    db: Session,
    drive: RecruitmentDrive,
    extracted: ExtractedRecruitmentSchema,
    email_id: Optional[int] = None,
    workflow_run_id: Optional[int] = None,
) -> dict[str, Any]:
    """
    Compare old vs new requirements, apply updates, recalculate eligibility,
    identify newly eligible and affected registered students, and log RecruitmentChangeHistory.
    """
    # Snapshot previous eligible set
    prev_results = {
        er.student_id: er.status
        for er in db.query(EligibilityResult).filter(EligibilityResult.drive_id == drive.id).all()
    }
    prev_eligible_ids = {sid for sid, st in prev_results.items() if st == "eligible"}

    field_changes: list[dict[str, Any]] = []

    def record_change(field: str, old_val: Any, new_val: Any) -> None:
        if old_val != new_val:
            field_changes.append({"field": field, "old_value": old_val, "new_value": new_val})

    if extracted.min_cgpa is not None and extracted.min_cgpa != drive.min_cgpa:
        record_change("min_cgpa", drive.min_cgpa, extracted.min_cgpa)
        drive.min_cgpa = extracted.min_cgpa

    if extracted.max_active_backlogs is not None and extracted.max_active_backlogs != drive.max_active_backlogs:
        record_change("max_active_backlogs", drive.max_active_backlogs, extracted.max_active_backlogs)
        drive.max_active_backlogs = extracted.max_active_backlogs

    if extracted.eligible_departments and sorted(extracted.eligible_departments) != sorted(drive.eligible_departments or []):
        record_change("eligible_departments", drive.eligible_departments, extracted.eligible_departments)
        drive.eligible_departments = extracted.eligible_departments

    if extracted.excluded_departments and sorted(extracted.excluded_departments) != sorted(drive.excluded_departments or []):
        record_change("excluded_departments", drive.excluded_departments, extracted.excluded_departments)
        drive.excluded_departments = extracted.excluded_departments

    if extracted.min_tenth_percentage is not None and extracted.min_tenth_percentage != drive.min_tenth_percentage:
        record_change("min_tenth_percentage", drive.min_tenth_percentage, extracted.min_tenth_percentage)
        drive.min_tenth_percentage = extracted.min_tenth_percentage

    if extracted.min_twelfth_percentage is not None and extracted.min_twelfth_percentage != drive.min_twelfth_percentage:
        record_change("min_twelfth_percentage", drive.min_twelfth_percentage, extracted.min_twelfth_percentage)
        drive.min_twelfth_percentage = extracted.min_twelfth_percentage

    new_deadline = parse_deadline(extracted.registration_deadline)
    if new_deadline and (not drive.registration_deadline or new_deadline.replace(tzinfo=None) != drive.registration_deadline.replace(tzinfo=None)):
        record_change(
            "registration_deadline",
            drive.registration_deadline.isoformat() if drive.registration_deadline else None,
            new_deadline.isoformat(),
        )
        drive.registration_deadline = new_deadline

    new_rec_date = _parse_iso_dt(extracted.recruitment_date, extracted.recruitment_time)
    if new_rec_date and (not drive.recruitment_date or new_rec_date.replace(tzinfo=None) != drive.recruitment_date.replace(tzinfo=None)):
        record_change(
            "recruitment_date",
            drive.recruitment_date.isoformat() if drive.recruitment_date else None,
            new_rec_date.isoformat(),
        )
        drive.recruitment_date = new_rec_date
        if extracted.recruitment_time:
            drive.recruitment_time = extracted.recruitment_time

    for flag in ("eligible_batches", "required_skills", "min_academic_percentage", "allow_placed_students"):
        proposed = getattr(extracted, flag)
        previous = getattr(drive, flag)
        if proposed is not None and proposed != [] and proposed != previous:
            record_change(flag, previous, proposed)
            setattr(drive, flag, proposed)

    if extracted.venue and extracted.venue != drive.venue:
        record_change("venue", drive.venue, extracted.venue)
        drive.venue = extracted.venue

    db.flush()

    # Recalculate eligibility
    eval_summary = evaluate_drive_eligibility(db, drive)
    new_results = {
        er.student_id: er.status
        for er in db.query(EligibilityResult).filter(EligibilityResult.drive_id == drive.id).all()
    }
    new_eligible_ids = {sid for sid, st in new_results.items() if st == "eligible"}

    newly_eligible_ids = sorted(new_eligible_ids - prev_eligible_ids)
    no_longer_eligible_ids = sorted(prev_eligible_ids - new_eligible_ids)

    # Check if any existing registered students lost eligibility — NEVER silently invalidate!
    registered_student_ids = {
        reg.student_id
        for reg in db.query(Registration).filter(Registration.drive_id == drive.id).all()
        if reg.student_id is not None
    }
    affected_registered_ids = sorted(registered_student_ids.intersection(no_longer_eligible_ids))
    requires_review = len(affected_registered_ids) > 0

    summary_parts = [f"Detected {len(field_changes)} requirement change(s) for {drive.company_name}."]
    if newly_eligible_ids:
        summary_parts.append(f"{len(newly_eligible_ids)} newly eligible student(s) identified.")
    if no_longer_eligible_ids:
        summary_parts.append(f"{len(no_longer_eligible_ids)} student(s) became ineligible.")
    if requires_review:
        summary_parts.append(
            f"Coordinator review required: {len(affected_registered_ids)} already-registered student(s) affected."
        )

    change_record = RecruitmentChangeHistory(
        drive_id=drive.id,
        email_id=email_id,
        workflow_run_id=workflow_run_id,
        field_changes=field_changes,
        newly_eligible_student_ids=newly_eligible_ids,
        no_longer_eligible_student_ids=no_longer_eligible_ids,
        affected_registered_student_ids=affected_registered_ids,
        requires_review=requires_review,
        review_status="pending_review" if requires_review else "auto_applied",
        summary=" ".join(summary_parts),
    )
    db.add(change_record)
    db.flush()

    return {
        "drive_id": drive.id,
        "change_history_id": change_record.id,
        "field_changes": field_changes,
        "newly_eligible_student_ids": newly_eligible_ids,
        "no_longer_eligible_student_ids": no_longer_eligible_ids,
        "affected_registered_student_ids": affected_registered_ids,
        "requires_review": requires_review,
        "evaluation_summary": eval_summary,
        "summary": change_record.summary,
    }

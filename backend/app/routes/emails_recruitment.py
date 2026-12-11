"""Recruitment Inbox, AI Extraction, Recruitment Drives, and Deterministic Eligibility Engine routes."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.agents.workflow_engine import create_workflow_run, execute_workflow_run
from app.config import settings
from app.database import get_db
from app.integrations import google_client
from app.models import (
    AppSetting,
    AuditLog,
    EligibilityResult,
    RecruitmentChangeHistory,
    RecruitmentDrive,
    RecruitmentEmail,
    Registration,
    Student,
)
from app.models.schemas import (
    DriveCreateRequest,
    DriveUpdateRequest,
    EmailIngestRequest,
    ProcessEmailRequest,
)
from app.services.eligibility_service import evaluate_drive_eligibility
from app.services.extraction_service import extract_recruitment_info
from app.services.update_detection_service import _parse_iso_dt
from app.utils.security import compute_content_hash

router = APIRouter(tags=["Recruitment Inbox, Drives & Eligibility"])


def _serialize_email(e: RecruitmentEmail) -> dict:
    return {
        "id": e.id,
        "message_id": e.message_id,
        "thread_id": e.thread_id,
        "content_hash": e.content_hash,
        "sender": e.sender,
        "subject": e.subject,
        "body": e.body,
        "received_at": e.received_at.isoformat() if e.received_at else None,
        "source": e.source,
        "is_recruitment": e.is_recruitment,
        "processed_status": e.processed_status,
        "extracted_data": e.extracted_data,
        "extraction_source": e.extraction_source,
        "extraction_confidence": e.extraction_confidence,
        "validation_status": e.validation_status,
        "missing_fields": e.missing_fields or [],
        "linked_drive_id": e.linked_drive_id,
        "is_update_email": e.is_update_email,
    }


def _serialize_drive(d: RecruitmentDrive, db: Session) -> dict:
    elig_counts = {"eligible": 0, "ineligible": 0, "requires_review": 0}
    for row in db.query(EligibilityResult).filter(EligibilityResult.drive_id == d.id).all():
        elig_counts[row.status] = elig_counts.get(row.status, 0) + 1
    reg_count = db.query(Registration).filter(Registration.drive_id == d.id).count()

    return {
        "id": d.id,
        "company_name": d.company_name,
        "company_initials": d.company_initials,
        "job_role": d.job_role,
        "job_description": d.job_description,
        "salary_package": d.salary_package,
        "eligible_batches": d.eligible_batches or [],
        "eligible_departments": d.eligible_departments or [],
        "excluded_departments": d.excluded_departments or [],
        "min_cgpa": d.min_cgpa,
        "min_tenth_percentage": d.min_tenth_percentage,
        "min_twelfth_percentage": d.min_twelfth_percentage,
        "min_academic_percentage": d.min_academic_percentage,
        "max_active_backlogs": d.max_active_backlogs,
        "required_skills": d.required_skills or [],
        "allow_placed_students": d.allow_placed_students,
        "no_restrictions": d.no_restrictions,
        "registration_deadline": d.registration_deadline.isoformat() if d.registration_deadline else None,
        "recruitment_date": d.recruitment_date.isoformat() if d.recruitment_date else None,
        "recruitment_time": d.recruitment_time,
        "venue": d.venue,
        "contact_info": d.contact_info,
        "selection_process": d.selection_process or [],
        "additional_requirements": d.additional_requirements or [],
        "source_evidence": d.source_evidence or {},
        "missing_information": d.missing_information or [],
        "extraction_source": d.extraction_source,
        "workflow_status": d.workflow_status,
        "execution_mode": d.execution_mode,
        "registration_form_url": d.registration_form_url,
        "google_form_id": d.google_form_id,
        "form_access_confirmed": bool(d.google_form_id and db.query(AppSetting).filter_by(key=f"form_access_confirmed_{d.id}").first()),
        "google_sheet_id": d.google_sheet_id,
        "google_sheet_url": d.google_sheet_url,
        "sandbox_sheet_path": d.sandbox_sheet_path,
        "google_calendar_event_id": d.google_calendar_event_id,
        "sandbox_ics_path": d.sandbox_ics_path,
        "is_archived": d.is_archived,
        "eligible_count": elig_counts["eligible"],
        "ineligible_count": elig_counts["ineligible"],
        "requires_review_count": elig_counts["requires_review"],
        "registration_count": reg_count,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


# --- Recruitment Inbox Routes ---

@router.get("/api/emails")
def list_emails(
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(RecruitmentEmail)
    if status and status != "ALL":
        q = q.filter(RecruitmentEmail.processed_status == status)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (RecruitmentEmail.subject.ilike(term))
            | (RecruitmentEmail.sender.ilike(term))
            | (RecruitmentEmail.body.ilike(term))
        )
    emails = q.order_by(RecruitmentEmail.received_at.desc()).all()
    return {"items": [_serialize_email(e) for e in emails], "total": len(emails)}


@router.post("/api/emails", status_code=201)
def create_email(payload: EmailIngestRequest, db: Session = Depends(get_db)):
    msg_id = payload.message_id or f"manual-{uuid.uuid4().hex[:12]}"
    c_hash = compute_content_hash(payload.sender, payload.subject, payload.body)

    dup = db.query(RecruitmentEmail).filter(
        (RecruitmentEmail.message_id == msg_id) | (RecruitmentEmail.content_hash == c_hash)
    ).first()
    if dup:
        return {
            "duplicate": True,
            "message": "Duplicate email prevented (matching message_id or content_hash).",
            "email": _serialize_email(dup),
        }

    email = RecruitmentEmail(
        message_id=msg_id,
        content_hash=c_hash,
        sender=payload.sender.strip(),
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        received_at=datetime.now(timezone.utc),
        source=payload.source,
        processed_status="unprocessed",
    )
    db.add(email)
    db.commit()
    db.refresh(email)
    return {"duplicate": False, "email": _serialize_email(email)}


@router.post("/api/emails/sync")
def sync_gmail_emails(db: Session = Depends(get_db)):
    from app.services.gmail_monitor import sync_gmail
    try:
        return sync_gmail(db, automatic=False)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/api/emails/process")
def process_email(payload: ProcessEmailRequest, db: Session = Depends(get_db)):
    email: Optional[RecruitmentEmail] = None
    if payload.email_id:
        email = db.query(RecruitmentEmail).filter(RecruitmentEmail.id == payload.email_id).first()
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")
        if email.processed_status == "processed" and not payload.run_agent:
            return {
                "duplicate_prevented": True,
                "message": "Email already processed; returning cached extraction.",
                "email": _serialize_email(email),
            }
    elif payload.sender and payload.subject and payload.body:
        c_hash = compute_content_hash(payload.sender, payload.subject, payload.body)
        existing = db.query(RecruitmentEmail).filter(RecruitmentEmail.content_hash == c_hash).first()
        if existing:
            email = existing
        else:
            email = RecruitmentEmail(
                message_id=f"manual-{uuid.uuid4().hex[:12]}",
                content_hash=c_hash,
                sender=payload.sender.strip(),
                subject=payload.subject.strip(),
                body=payload.body.strip(),
                received_at=datetime.now(timezone.utc),
                source="manual",
                processed_status="unprocessed",
            )
            db.add(email)
            db.flush()
    else:
        raise HTTPException(status_code=400, detail="Provide email_id or sender/subject/body")

    extracted = extract_recruitment_info(email.sender, email.subject, email.body, email.received_at)
    email.extracted_data = extracted.model_dump()
    email.extraction_source = extracted.extraction_source
    email.extraction_confidence = extracted.extraction_confidence
    email.validation_status = extracted.validation_status
    email.missing_fields = extracted.missing_information
    email.is_recruitment = extracted.is_recruitment
    email.is_update_email = extracted.is_update_email
    if extracted.validation_status == "needs_review":
        email.processed_status = "requires_review"

    db.add(
        AuditLog(
            actor="CampusPilot Extractor",
            action=f"Extracted recruitment data from email #{email.id}",
            tool_used=extracted.extraction_source,
            execution_status="success" if extracted.validation_status == "valid" else "pending_approval",
            decision_explanation=(
                f"Company={extracted.company_name}, Role={extracted.job_role}, "
                f"Validation={extracted.validation_status}, Source={extracted.extraction_source}"
            ),
        )
    )
    db.commit()
    db.refresh(email)

    workflow_run = None
    if payload.run_agent:
        try:
            run = create_workflow_run(db, email_id=email.id, autopilot=payload.autopilot)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        run = execute_workflow_run(db, run.id)
        workflow_run = {"id": run.id, "status": run.status, "drive_id": run.drive_id}

    return {
        "duplicate_prevented": False,
        "email": _serialize_email(email),
        "extracted": extracted.model_dump(),
        "workflow_run": workflow_run,
    }


# --- Recruitment Drives & Eligibility Routes ---

@router.get("/api/recruitment")
def list_drives(include_archived: bool = False, db: Session = Depends(get_db)):
    q = db.query(RecruitmentDrive)
    if not include_archived:
        q = q.filter(RecruitmentDrive.is_archived == False)
    drives = q.order_by(RecruitmentDrive.created_at.desc()).all()
    return {"items": [_serialize_drive(d, db) for d in drives]}


@router.post("/api/recruitment", status_code=201)
def create_drive(payload: DriveCreateRequest, db: Session = Depends(get_db)):
    words = [w for w in payload.company_name.split() if w]
    initials = (words[0][0] + words[1][0]).upper() if len(words) >= 2 else payload.company_name[:2].upper()

    drive = RecruitmentDrive(
        company_name=payload.company_name.strip(),
        company_initials=initials,
        job_role=payload.job_role.strip(),
        job_description=payload.job_description,
        salary_package=payload.salary_package,
        eligible_batches=payload.eligible_batches,
        eligible_departments=payload.eligible_departments,
        excluded_departments=payload.excluded_departments,
        min_cgpa=payload.min_cgpa,
        min_tenth_percentage=payload.min_tenth_percentage,
        min_twelfth_percentage=payload.min_twelfth_percentage,
        min_academic_percentage=payload.min_academic_percentage,
        max_active_backlogs=payload.max_active_backlogs,
        required_skills=payload.required_skills,
        allow_placed_students=payload.allow_placed_students,
        no_restrictions=payload.no_restrictions,
        registration_deadline=_parse_iso_dt(payload.registration_deadline),
        recruitment_date=_parse_iso_dt(payload.recruitment_date, payload.recruitment_time),
        recruitment_time=payload.recruitment_time,
        venue=payload.venue,
        contact_info=payload.contact_info,
        selection_process=payload.selection_process,
        additional_requirements=payload.additional_requirements,
        workflow_status="active",
        extraction_source="manual",
    )
    db.add(drive)
    db.flush()
    drive.registration_form_url = f"/registrations?drive_id={drive.id}"
    evaluate_drive_eligibility(db, drive)
    db.commit()
    db.refresh(drive)
    return _serialize_drive(drive, db)


@router.post("/api/recruitment/{drive_id}/confirm-form-access")
def confirm_form_access(drive_id: int, db: Session = Depends(get_db)):
    from app.routes.auth_dashboard import _set_setting
    drive = db.get(RecruitmentDrive, drive_id)
    if not drive or drive.execution_mode != "live" or not drive.google_form_id or not drive.registration_form_url:
        raise HTTPException(409, "This drive has no published CampusPilot Google Form.")
    _set_setting(db, f"form_access_confirmed_{drive_id}", drive.google_form_id)
    db.add(AuditLog(actor="Coordinator", action="Confirmed Google Form responder access",
                    tool_used="ApprovalController", execution_status="success", external_resource_id=drive.google_form_id,
                    decision_explanation="The coordinator verified access as an intended responder."))
    db.commit()
    return {"confirmed": True}


@router.get("/api/recruitment/{drive_id}")
def get_drive_details(drive_id: int, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")
    data = _serialize_drive(drive, db)
    changes = (
        db.query(RecruitmentChangeHistory)
        .filter(RecruitmentChangeHistory.drive_id == drive_id)
        .order_by(RecruitmentChangeHistory.created_at.desc())
        .all()
    )
    data["change_history"] = [
        {
            "id": c.id,
            "field_changes": c.field_changes,
            "newly_eligible_count": len(c.newly_eligible_student_ids or []),
            "no_longer_eligible_count": len(c.no_longer_eligible_student_ids or []),
            "affected_registered_count": len(c.affected_registered_student_ids or []),
            "requires_review": c.requires_review,
            "review_status": c.review_status,
            "summary": c.summary,
            "created_at": c.created_at.isoformat(),
        }
        for c in changes
    ]
    return data


@router.put("/api/recruitment/{drive_id}")
def update_drive(drive_id: int, payload: DriveUpdateRequest, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k == "registration_deadline" and isinstance(v, str):
            setattr(drive, k, _parse_iso_dt(v))
        elif k == "recruitment_date" and isinstance(v, str):
            setattr(drive, k, _parse_iso_dt(v, updates.get("recruitment_time") or drive.recruitment_time))
        else:
            setattr(drive, k, v)
    evaluate_drive_eligibility(db, drive)
    db.commit()
    db.refresh(drive)
    return _serialize_drive(drive, db)


@router.post("/api/recruitment/{drive_id}/recalculate")
def recalculate_drive_eligibility(drive_id: int, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")
    summary = evaluate_drive_eligibility(db, drive)
    db.commit()
    return summary


@router.get("/api/recruitment/{drive_id}/export")
def export_eligible_students(drive_id: int, db: Session = Depends(get_db)):
    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Recruitment drive not found")
    rows = (
        db.query(EligibilityResult, Student)
        .join(Student, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.drive_id == drive_id, EligibilityResult.status == "eligible")
        .all()
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Reg Number", "Name", "Email", "Department", "Batch", "CGPA", "Backlogs", "Reason"])
    for er, st in rows:
        writer.writerow([st.reg_number, st.name, st.email, st.department, st.graduation_year, st.cgpa, st.active_backlogs, er.explanation])
    out.seek(0)
    filename = f"{drive.company_name.replace(' ', '_')}_eligible_students.csv"
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/api/recruitment/{drive_id}/sandbox-sheet")
def download_sandbox_sheet(drive_id: int):
    filepath = settings.sandbox_exports_dir / f"drive_{drive_id}_tracking.xlsx"
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Sandbox tracking spreadsheet not generated yet for this drive")
    return FileResponse(
        path=str(filepath),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"drive_{drive_id}_tracking.xlsx",
    )


@router.get("/api/eligibility")
def list_eligibility(drive_id: int, db: Session = Depends(get_db)):
    if not db.get(RecruitmentDrive, drive_id):
        raise HTTPException(404, "Drive not found")
    rows = db.query(EligibilityResult).filter_by(drive_id=drive_id).order_by(EligibilityResult.student_id).all()
    return {"items": [{"student_id": row.student_id, "status": row.status, "passed_criteria": row.passed_criteria,
                       "failed_criteria": row.failed_criteria, "missing_information": row.missing_information,
                       "explanation": row.explanation} for row in rows]}


@router.post("/api/eligibility/evaluate")
def evaluate_eligibility_endpoint(
    drive_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    recalculate: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if not drive_id:
        first_drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.is_archived == False).order_by(RecruitmentDrive.id.desc()).first()
        if not first_drive:
            return {"drive": None, "summary": {"eligible_count": 0, "ineligible_count": 0, "requires_review_count": 0}, "results": []}
        drive_id = first_drive.id

    drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.id == drive_id).first()
    if not drive:
        raise HTTPException(status_code=404, detail="Drive not found")

    if recalculate or db.query(EligibilityResult).filter(EligibilityResult.drive_id == drive_id).count() == 0:
        evaluate_drive_eligibility(db, drive)
        db.commit()

    q = (
        db.query(EligibilityResult, Student)
        .join(Student, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.drive_id == drive_id)
    )
    if status_filter and status_filter != "ALL":
        q = q.filter(EligibilityResult.status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter((Student.name.ilike(term)) | (Student.reg_number.ilike(term)) | (Student.department.ilike(term)))

    rows = q.order_by(EligibilityResult.status.asc(), Student.cgpa.desc()).all()
    all_counts = {"eligible": 0, "ineligible": 0, "requires_review": 0}
    for er in db.query(EligibilityResult).filter(EligibilityResult.drive_id == drive_id).all():
        all_counts[er.status] = all_counts.get(er.status, 0) + 1

    return {
        "drive": _serialize_drive(drive, db),
        "summary": {
            "total": sum(all_counts.values()),
            "eligible_count": all_counts["eligible"],
            "ineligible_count": all_counts["ineligible"],
            "requires_review_count": all_counts["requires_review"],
        },
        "results": [
            {
                "student_id": st.id,
                "reg_number": st.reg_number,
                "name": st.name,
                "email": st.email,
                "department": st.department,
                "graduation_year": st.graduation_year,
                "cgpa": st.cgpa,
                "active_backlogs": st.active_backlogs,
                "skills": st.skills,
                "placement_status": st.placement_status,
                "status": er.status,
                "passed_criteria": er.passed_criteria,
                "failed_criteria": er.failed_criteria,
                "missing_information": er.missing_information,
                "explanation": er.explanation,
            }
            for er, st in rows
        ],
    }

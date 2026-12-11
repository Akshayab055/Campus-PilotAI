"""Student directory CRUD, search, pagination, filtering, CSV import & export."""
from __future__ import annotations

import csv
import io
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import EligibilityResult, Registration, Student
from app.models.schemas import StudentCreate, StudentUpdate

router = APIRouter(prefix="/api/students", tags=["Student Directory"])


def _serialize_student(s: Student) -> dict:
    return {
        "id": s.id,
        "student_code": s.student_code,
        "reg_number": s.reg_number,
        "name": s.name,
        "email": s.email,
        "department": s.department,
        "graduation_year": s.graduation_year,
        "cgpa": s.cgpa,
        "tenth_percentage": s.tenth_percentage,
        "twelfth_percentage": s.twelfth_percentage,
        "active_backlogs": s.active_backlogs,
        "skills": s.skills or [],
        "placement_status": s.placement_status,
        "placed_company": s.placed_company,
        "registration_status": s.registration_status,
        "is_authorized_recipient": s.is_authorized_recipient,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


@router.get("")
def list_students(
    search: Optional[str] = None,
    department: Optional[str] = None,
    min_cgpa: Optional[float] = None,
    placement_status: Optional[str] = None,
    graduation_year: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(Student)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Student.name.ilike(term),
                Student.reg_number.ilike(term),
                Student.email.ilike(term),
                Student.student_code.ilike(term),
            )
        )
    if department and department != "ALL":
        q = q.filter(Student.department == department)
    if min_cgpa is not None:
        q = q.filter(Student.cgpa != None, Student.cgpa >= min_cgpa)
    if placement_status and placement_status != "ALL":
        q = q.filter(Student.placement_status == placement_status)
    if graduation_year:
        q = q.filter(Student.graduation_year == graduation_year)

    total = q.count()
    items = (
        q.order_by(Student.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_student(s) for s in items],
    }


@router.get("/sample")
def download_student_sample():
    from fastapi.responses import FileResponse
    from app.config import PROJECT_ROOT

    return FileResponse(PROJECT_ROOT / "sample_data" / "students_sample.csv",
                        media_type="text/csv", filename="campuspilot-student-sample.csv")


@router.get("/export")
def export_students_csv(db: Session = Depends(get_db)):
    students = db.query(Student).order_by(Student.id.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "student_code",
            "reg_number",
            "name",
            "email",
            "department",
            "graduation_year",
            "cgpa",
            "tenth_percentage",
            "twelfth_percentage",
            "active_backlogs",
            "skills",
            "placement_status",
            "placed_company",
            "registration_status",
        ]
    )
    for s in students:
        writer.writerow(
            [
                s.student_code,
                s.reg_number,
                s.name,
                s.email,
                s.department,
                s.graduation_year,
                s.cgpa if s.cgpa is not None else "",
                s.tenth_percentage if s.tenth_percentage is not None else "",
                s.twelfth_percentage if s.twelfth_percentage is not None else "",
                s.active_backlogs,
                "|".join(s.skills or []),
                s.placement_status,
                s.placed_company or "",
                s.registration_status,
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=campuspilot_students.csv"},
    )


@router.post("/import")
async def import_students_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = (await file.read()).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(content))
    imported = 0
    updated = 0
    errors: list[str] = []

    for row_num, row in enumerate(reader, start=2):
        try:
            reg_no = (row.get("reg_number") or "").strip()
            email = (row.get("email") or "").strip()
            name = (row.get("name") or "").strip()
            if not reg_no or not email or not name:
                errors.append(f"Row {row_num}: Missing reg_number, name, or email")
                continue

            skills_raw = row.get("skills") or ""
            skills = [sk.strip() for sk in skills_raw.replace(",", "|").split("|") if sk.strip()]

            def _opt_float(v: Optional[str]) -> Optional[float]:
                val = (v or "").strip()
                return float(val) if val else None

            existing = db.query(Student).filter(Student.reg_number == reg_no).first()
            if existing:
                existing.name = name
                existing.email = email
                existing.department = (row.get("department") or existing.department).strip()
                existing.graduation_year = int(row.get("graduation_year") or existing.graduation_year)
                existing.cgpa = _opt_float(row.get("cgpa"))
                existing.tenth_percentage = _opt_float(row.get("tenth_percentage"))
                existing.twelfth_percentage = _opt_float(row.get("twelfth_percentage"))
                existing.active_backlogs = int(row.get("active_backlogs") or 0)
                existing.skills = skills
                existing.placement_status = (row.get("placement_status") or "unplaced").strip()
                existing.placed_company = (row.get("placed_company") or "").strip() or None
                updated += 1
            else:
                code = (row.get("student_code") or "").strip() or f"STU-{row.get('graduation_year') or 2027}-{reg_no}"
                db.add(
                    Student(
                        student_code=code,
                        reg_number=reg_no,
                        name=name,
                        email=email,
                        department=(row.get("department") or "CSE").strip(),
                        graduation_year=int(row.get("graduation_year") or 2027),
                        cgpa=_opt_float(row.get("cgpa")),
                        tenth_percentage=_opt_float(row.get("tenth_percentage")),
                        twelfth_percentage=_opt_float(row.get("twelfth_percentage")),
                        active_backlogs=int(row.get("active_backlogs") or 0),
                        skills=skills,
                        placement_status=(row.get("placement_status") or "unplaced").strip(),
                        placed_company=(row.get("placed_company") or "").strip() or None,
                    )
                )
                imported += 1
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")

    db.commit()
    return {"imported": imported, "updated": updated, "errors": errors}


@router.get("/{student_id}")
def get_student_profile(student_id: int, db: Session = Depends(get_db)):
    s = db.query(Student).filter(Student.id == student_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Student not found")
    elig = db.query(EligibilityResult).filter(EligibilityResult.student_id == s.id).all()
    regs = db.query(Registration).filter(Registration.student_id == s.id).all()
    data = _serialize_student(s)
    data["eligibility_history"] = [
        {
            "drive_id": e.drive_id,
            "company_name": e.drive.company_name if e.drive else None,
            "job_role": e.drive.job_role if e.drive else None,
            "status": e.status,
            "explanation": e.explanation,
            "passed_criteria": e.passed_criteria,
            "failed_criteria": e.failed_criteria,
        }
        for e in elig
    ]
    data["registrations"] = [
        {
            "drive_id": r.drive_id,
            "company_name": r.drive.company_name if r.drive else None,
            "registered_at": r.registered_at.isoformat(),
            "source": r.source,
        }
        for r in regs
    ]
    return data


@router.post("", status_code=201)
def create_student(payload: StudentCreate, db: Session = Depends(get_db)):
    if db.query(Student).filter(or_(Student.reg_number == payload.reg_number, Student.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="Student with this registration number or email already exists")

    next_num = db.query(Student).count() + 1
    code = payload.student_code or f"STU-{payload.graduation_year}-{next_num:03d}"
    student = Student(
        student_code=code,
        reg_number=payload.reg_number.strip(),
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        department=payload.department.strip(),
        graduation_year=payload.graduation_year,
        cgpa=payload.cgpa,
        tenth_percentage=payload.tenth_percentage,
        twelfth_percentage=payload.twelfth_percentage,
        active_backlogs=payload.active_backlogs,
        skills=payload.skills,
        placement_status=payload.placement_status,
        placed_company=payload.placed_company,
        is_authorized_recipient=payload.is_authorized_recipient,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return _serialize_student(student)


@router.put("/{student_id}")
def update_student(student_id: int, payload: StudentUpdate, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, field, value)
    db.commit()
    db.refresh(student)
    return _serialize_student(student)


@router.delete("/{student_id}")
def delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    db.delete(student)
    db.commit()
    return {"deleted": True, "id": student_id}

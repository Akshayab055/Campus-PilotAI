"""Sandbox mode artifact generators: downloadable Excel spreadsheets, local forms, and sandbox outbox."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy.orm import Session

from app.config import settings
from app.models import EligibilityResult, RecruitmentDrive, Registration, Student


def generate_sandbox_spreadsheet(db: Session, drive: RecruitmentDrive) -> dict[str, Any]:
    """Generate a formatted .xlsx tracking spreadsheet of eligible students for a drive."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Eligible Students"

    headers = [
        "Student Code",
        "Reg Number",
        "Name",
        "Email",
        "Department",
        "Batch",
        "CGPA",
        "10th %",
        "12th %",
        "Backlogs",
        "Eligibility Status",
        "Registration Status",
        "Decision Reason",
    ]
    ws.append(headers)
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    results = (
        db.query(EligibilityResult, Student)
        .join(Student, EligibilityResult.student_id == Student.id)
        .filter(EligibilityResult.drive_id == drive.id)
        .order_by(EligibilityResult.status.asc(), Student.cgpa.desc())
        .all()
    )
    registered_regnos = {
        r.reg_number
        for r in db.query(Registration).filter(Registration.drive_id == drive.id).all()
    }

    eligible_rows = 0
    for er, st in results:
        if er.status == "eligible":
            eligible_rows += 1
        reg_status = "Registered" if st.reg_number in registered_regnos else "Not Registered"
        ws.append(
            [
                st.student_code,
                st.reg_number,
                st.name,
                st.email,
                st.department,
                st.graduation_year,
                st.cgpa if st.cgpa is not None else "Missing",
                st.tenth_percentage if st.tenth_percentage is not None else "Missing",
                st.twelfth_percentage if st.twelfth_percentage is not None else "Missing",
                st.active_backlogs,
                er.status.upper(),
                reg_status,
                er.explanation,
            ]
        )

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=12)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 48)

    filename = f"drive_{drive.id}_tracking.xlsx"
    filepath = settings.sandbox_exports_dir / filename
    wb.save(filepath)

    download_url = f"/api/recruitment/{drive.id}/sandbox-sheet"
    drive.sandbox_sheet_path = download_url
    db.flush()

    return {
        "filename": filename,
        "download_url": download_url,
        "eligible_rows": eligible_rows,
        "total_rows": len(results),
    }

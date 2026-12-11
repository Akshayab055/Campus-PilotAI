"""Deterministic rule-based student eligibility evaluation engine."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session

from app.models import EligibilityResult, RecruitmentDrive, Student


ALL_DEPARTMENTS = ["CSE", "IT", "AI&DS", "AI&ML", "ECE", "EEE", "Mechanical", "Civil"]


def evaluate_student_against_drive(student: Student, drive: RecruitmentDrive) -> dict[str, Any]:
    """
    Deterministically evaluate a single student against every applicable company requirement.
    Returns dict with status ('eligible' | 'ineligible' | 'requires_review'),
    passed_criteria, failed_criteria, missing_information, and explanation.
    """
    passed: list[str] = []
    failed: list[str] = []
    missing: list[str] = []

    if drive.no_restrictions:
        passed.append("Open drive eligibility")
    if student.placement_status == "opted_out":
        failed.append("Student has opted out of campus placements")
    elif not drive.allow_placed_students:
        if not student.placement_status:
            missing.append("Student placement status is missing")
        elif student.placement_status == "placed":
            failed.append("Drive is restricted to unplaced students")
        else:
            passed.append("Placement status is unplaced")

    # 2. Graduation batch
    if drive.eligible_batches:
        if student.graduation_year is None:
            missing.append("Student graduation year is missing")
        elif student.graduation_year in drive.eligible_batches:
            passed.append(f"Batch {student.graduation_year} matches eligible batches")
        else:
            failed.append(f"Batch {student.graduation_year} not in eligible batches {drive.eligible_batches}")

    # 3. Department inclusion & exclusion
    dept = student.department
    excluded = [d.strip() for d in (drive.excluded_departments or [])]
    eligible_depts = [d.strip() for d in (drive.eligible_departments or [])]

    if not dept and (excluded or eligible_depts):
        missing.append("Student department is missing")
    elif dept in excluded:
        failed.append(f"Department {dept} is explicitly excluded")
    elif eligible_depts:
        if dept in eligible_depts:
            passed.append(f"Department {dept} is in eligible departments")
        else:
            failed.append(f"Department {dept} not in eligible departments ({', '.join(eligible_depts)})")
    else:
        passed.append(f"Department {dept} is eligible")

    # 4. Minimum CGPA
    if drive.min_cgpa is not None:
        if student.cgpa is None:
            missing.append("Student CGPA is missing")
        elif student.cgpa >= drive.min_cgpa:
            passed.append(f"CGPA {student.cgpa:.2f} >= required {drive.min_cgpa:.2f}")
        else:
            failed.append(f"CGPA {student.cgpa:.2f} < minimum {drive.min_cgpa:.2f}")

    # 5. Minimum 10th / 12th / Academic percentages
    min_10 = drive.min_tenth_percentage if drive.min_tenth_percentage is not None else drive.min_academic_percentage
    min_12 = drive.min_twelfth_percentage if drive.min_twelfth_percentage is not None else drive.min_academic_percentage

    if min_10 is not None:
        if student.tenth_percentage is None:
            missing.append("Student 10th percentage is missing")
        elif student.tenth_percentage >= min_10:
            passed.append(f"10th percentage {student.tenth_percentage:.1f}% >= {min_10:.1f}%")
        else:
            failed.append(f"10th percentage {student.tenth_percentage:.1f}% < minimum {min_10:.1f}%")

    if min_12 is not None:
        if student.twelfth_percentage is None:
            missing.append("Student 12th percentage is missing")
        elif student.twelfth_percentage >= min_12:
            passed.append(f"12th percentage {student.twelfth_percentage:.1f}% >= {min_12:.1f}%")
        else:
            failed.append(f"12th percentage {student.twelfth_percentage:.1f}% < minimum {min_12:.1f}%")

    # 6. Active backlogs
    if drive.max_active_backlogs is not None:
        if student.active_backlogs is None:
            missing.append("Student backlog count is missing")
        elif student.active_backlogs <= drive.max_active_backlogs:
            passed.append(f"Active backlogs {student.active_backlogs} <= allowed {drive.max_active_backlogs}")
        else:
            failed.append(f"Active backlogs {student.active_backlogs} > maximum allowed {drive.max_active_backlogs}")

    # 7. Required skills (supports OR groups stored as 'Java|Python' or individual skills)
    if drive.required_skills and not student.skills:
        missing.append("Student skills are missing")
    elif drive.required_skills:
        student_skills_lower = {s.strip().lower() for s in (student.skills or [])}
        missing_skills: list[str] = []
        matched_skills: list[str] = []
        for req in drive.required_skills:
            # Allow 'Java or Python' / 'Java|Python' semantics
            if "|" in req:
                options = [opt.strip() for opt in req.split("|") if opt.strip()]
                if any(opt.lower() in student_skills_lower for opt in options):
                    matched_skills.append(" or ".join(options))
                else:
                    missing_skills.append(" or ".join(options))
            elif " or " in req.lower():
                options = [opt.strip() for opt in req.replace(" OR ", " or ").split(" or ") if opt.strip()]
                if any(opt.lower() in student_skills_lower for opt in options):
                    matched_skills.append(" or ".join(options))
                else:
                    missing_skills.append(" or ".join(options))
            else:
                if req.strip().lower() in student_skills_lower:
                    matched_skills.append(req.strip())
                else:
                    missing_skills.append(req.strip())

        if missing_skills:
            failed.append(f"Missing required skill(s): {', '.join(missing_skills)}")
        if matched_skills:
            passed.append(f"Matched required skill(s): {', '.join(matched_skills)}")

    if failed:
        status = "ineligible"
        explanation = f"Ineligible: {'; '.join(failed)}."
    elif missing:
        status = "requires_review"
        explanation = f"Requires review: Missing student data ({', '.join(missing)})."
    else:
        status = "eligible"
        explanation = f"Eligible: Meets all requirements ({'; '.join(passed[:4])})."

    return {
        "status": status,
        "passed_criteria": passed,
        "failed_criteria": failed,
        "missing_information": missing,
        "explanation": explanation,
    }


def evaluate_drive_eligibility(db: Session, drive: RecruitmentDrive) -> dict[str, Any]:
    """Evaluate all students in DB for a recruitment drive and persist EligibilityResult records."""
    students = db.query(Student).order_by(Student.id.asc()).all()
    existing_map = {
        er.student_id: er
        for er in db.query(EligibilityResult).filter(EligibilityResult.drive_id == drive.id).all()
    }

    counts = {"eligible": 0, "ineligible": 0, "requires_review": 0}
    now = datetime.now(timezone.utc)

    for student in students:
        res = evaluate_student_against_drive(student, drive)
        counts[res["status"]] += 1

        if student.id in existing_map:
            record = existing_map[student.id]
            record.status = res["status"]
            record.passed_criteria = res["passed_criteria"]
            record.failed_criteria = res["failed_criteria"]
            record.missing_information = res["missing_information"]
            record.explanation = res["explanation"]
            record.evaluated_at = now
        else:
            db.add(
                EligibilityResult(
                    drive_id=drive.id,
                    student_id=student.id,
                    status=res["status"],
                    passed_criteria=res["passed_criteria"],
                    failed_criteria=res["failed_criteria"],
                    missing_information=res["missing_information"],
                    explanation=res["explanation"],
                    evaluated_at=now,
                )
            )

    db.flush()
    return {
        "drive_id": drive.id,
        "total_evaluated": len(students),
        "eligible_count": counts["eligible"],
        "ineligible_count": counts["ineligible"],
        "requires_review_count": counts["requires_review"],
    }

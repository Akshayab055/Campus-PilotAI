"""Validate Google Forms submissions against the live drive's eligibility snapshot."""
from sqlalchemy.exc import IntegrityError

from app.integrations.google_client import forms_fetch_responses
from app.models import AuditLog, EligibilityResult, Registration, Student


def sync_form(db, drive):
    responses = forms_fetch_responses(db, drive.google_form_id)
    added = review = 0
    for response in responses:
        answers = response["answers"]
        number = answers.get("Registration Number", "").strip().upper()
        existing = db.query(Registration).filter_by(drive_id=drive.id, external_response_id=response["response_id"]).first()
        if existing:
            continue
        student = db.query(Student).filter_by(reg_number=number).first()
        eligibility = db.query(EligibilityResult).filter_by(drive_id=drive.id, student_id=student.id).first() if student else None
        email = answers.get("Email Address", "").strip().lower()
        department = answers.get("Department", "").strip()
        name = answers.get("Student Full Name", "").strip()
        confirmed = answers.get("Will you participate? (Yes/No)", "").strip().casefold() == "yes"
        duplicate = db.query(Registration).filter_by(drive_id=drive.id, reg_number=number).first()
        if duplicate and duplicate.approval_status == "approved":
            continue
        try:
            cgpa = float(answers.get("Current CGPA", ""))
            cgpa = cgpa if 0 <= cgpa <= 10 else None
        except ValueError:
            cgpa = None
        valid = bool(student and eligibility and eligibility.status == "eligible" and confirmed
                     and email == student.email.lower() and department.casefold() == student.department.casefold()
                     and name.casefold() == student.name.casefold() and cgpa == student.cgpa)
        if duplicate:
            if not valid:
                continue
            duplicate.student_id = student.id
            duplicate.student_name = name[:255]
            duplicate.email = email[:255]
            duplicate.department = department[:64]
            duplicate.cgpa = cgpa
            duplicate.confirmed_participation = True
            duplicate.external_response_id = response["response_id"]
            duplicate.approval_status = "approved"
            added += 1
            continue
        try:
            with db.begin_nested():
                db.add(Registration(drive_id=drive.id, student_id=student.id if valid else None,
                                    student_name=name[:255], reg_number=number[:64] or response["response_id"][:64],
                                    email=email[:255], department=department[:64], cgpa=cgpa,
                                    confirmed_participation=confirmed, source="google_forms",
                                    external_response_id=response["response_id"],
                                    approval_status="approved" if valid else "requires_review"))
                db.flush()
            added += int(valid)
            review += int(not valid)
        except IntegrityError:
            continue
    if added or review:
        db.add(AuditLog(actor="Registration monitor", action="Imported Google Forms responses",
                        tool_used="fetch_registration_responses", execution_status="success",
                        decision_explanation=f"{added} validated, {review} require review"))
    db.commit()
    return {"responses_fetched": len(responses), "registered": added, "requires_review": review}

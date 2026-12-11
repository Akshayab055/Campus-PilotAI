"""Database initialization, realistic synthetic student dataset, and 5+ recruitment scenarios."""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AppSetting,
    AuditLog,
    CalendarEvent,
    IntegrationSetting,
    RecruitmentDrive,
    RecruitmentEmail,
    Student,
    User,
)
from app.utils.security import compute_content_hash, hash_password, verify_password


FIRST_NAMES = [
    "Aarav", "Aditi", "Akshay", "Ananya", "Arjun", "Bhavana", "Charan", "Deepika",
    "Dev", "Divya", "Eshan", "Farhan", "Gaurav", "Harini", "Ishaan", "Janani",
    "Karthik", "Kavya", "Lakshmi", "Madhav", "Meera", "Nikhil", "Nithya", "Pranav",
    "Priya", "Rahul", "Rakshitha", "Rohan", "Sahana", "Sanjay", "Shreya", "Siddharth",
    "Sneha", "Surya", "Tanvi", "Varun", "Vidya", "Vikram", "Yash", "Zoya",
]

LAST_NAMES = [
    "Nair", "Sharma", "Reddy", "Iyer", "Patel", "Kumar", "Rao", "Verma",
    "Menon", "Gupta", "Joshi", "Krishnan", "Das", "Bhat", "Pillai", "Choudhary",
    "Srinivasan", "Agarwal", "Kulkarni", "Subramanian",
]

DEPARTMENTS = ["CSE", "IT", "AI&DS", "AI&ML", "ECE", "EEE", "Mechanical", "Civil"]

TECH_SKILL_POOLS = {
    "CSE": ["Python", "Java", "TypeScript", "React", "SQL", "Docker", "System Design", "C++"],
    "IT": ["Java", "Python", "JavaScript", "Node.js", "SQL", "AWS", "REST APIs"],
    "AI&DS": ["Python", "Machine Learning", "SQL", "Pandas", "TensorFlow", "Java", "FastAPI"],
    "AI&ML": ["Python", "PyTorch", "Deep Learning", "Scikit-learn", "Java", "SQL", "NLP"],
    "ECE": ["C", "C++", "Python", "Embedded Systems", "VLSI", "MATLAB", "IoT"],
    "EEE": ["MATLAB", "Simulink", "Python", "Power Systems", "PLC", "C"],
    "Mechanical": ["AutoCAD", "SolidWorks", "ANSYS", "Python", "Thermodynamics", "CAM"],
    "Civil": ["AutoCAD", "STAAD.Pro", "Revit", "Project Management", "GIS", "Excel"],
}


def build_sample_emails(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    d1_deadline = (now + timedelta(days=5)).strftime("%Y-%m-%d")
    d1_date = (now + timedelta(days=10)).strftime("%Y-%m-%d")
    d2_deadline = (now + timedelta(days=7)).strftime("%Y-%m-%d")
    d2_date = (now + timedelta(days=12)).strftime("%Y-%m-%d")
    d3_deadline = (now + timedelta(days=6)).strftime("%Y-%m-%d")
    d3_date = (now + timedelta(days=14)).strftime("%Y-%m-%d")
    d5_deadline = (now + timedelta(days=4)).strftime("%Y-%m-%d")
    d5_date = (now + timedelta(days=9)).strftime("%Y-%m-%d")

    return [
        {
            "message_id": "sample-msg-technova-001",
            "sender": "campus-hiring@technova.io",
            "subject": "Campus Recruitment Drive 2027: TechNova Solutions - Software Engineer (12.5 LPA)",
            "received_at": now - timedelta(hours=3),
            "source": "sample",
            "is_recruitment": True,
            "body": (
                f"Dear Placement Coordinator,\n\n"
                f"TechNova Solutions is pleased to invite final-year students from the 2027 graduation batch for our Software Engineer campus recruitment drive.\n\n"
                f"Role: Software Engineer (Full-Stack & Cloud Platform)\n"
                f"Compensation: 12.5 LPA (CTC)\n"
                f"Job Description: Build scalable backend microservices, React web interfaces, and AI-assisted developer tooling.\n\n"
                f"Eligibility Criteria:\n"
                f"- Graduation Batch: 2027 batch only\n"
                f"- Eligible Departments: CSE, IT, AI&DS\n"
                f"- Minimum CGPA: 7.5\n"
                f"- Maximum Active Backlogs: 0 (No active backlogs permitted)\n"
                f"- Required Skills: Students with Java or Python knowledge\n"
                f"- Placement Policy: Open only to students who are not already placed\n\n"
                f"Schedule & Venue:\n"
                f"- Registration Deadline: {d1_deadline}\n"
                f"- Recruitment Date: {d1_date}\n"
                f"- Time: 09:30 AM\n"
                f"- Venue: Main Auditorium & Placement Seminar Hall A\n"
                f"- Selection Process: Online Coding Assessment, Technical Interview (2 Rounds), HR Discussion\n\n"
                f"Contact: Meera Krishnan (campus-hiring@technova.io, +91-98400-11223)\n"
                f"Regards,\nTechNova University Relations"
            ),
        },
        {
            "message_id": "sample-msg-cloudbridge-002",
            "sender": "talent@cloudbridge.dev",
            "subject": "Open Campus Hiring: CloudBridge Systems - Graduate Associate Trainee",
            "received_at": now - timedelta(hours=5),
            "source": "sample",
            "is_recruitment": True,
            "body": (
                f"Hello Placement Team,\n\n"
                f"CloudBridge Systems is conducting an open-to-all campus drive for Graduate Associate Trainees.\n\n"
                f"Job Role: Graduate Associate Trainee\n"
                f"Salary Package: 6.5 LPA\n"
                f"Job Description: Rotational engineering and operations track across cloud reliability, QA automation, and customer engineering.\n\n"
                f"Eligibility Criteria:\n"
                f"- No eligibility restrictions: All departments are eligible\n"
                f"- Batch: 2027\n"
                f"- No minimum CGPA cutoff\n"
                f"- Active backlogs permitted\n"
                f"- Already placed students may also apply\n\n"
                f"Schedule:\n"
                f"- Registration Deadline: {d2_deadline}\n"
                f"- Drive Date: {d2_date}\n"
                f"- Time: 10:00 AM\n"
                f"- Venue: Virtual (Zoom Assessment Link shared post registration)\n"
                f"- Selection Process: Aptitude Test, Group Discussion, Personal Interview\n\n"
                f"Contact: talent@cloudbridge.dev\n"
                f"Best regards,\nCloudBridge Campus Team"
            ),
        },
        {
            "message_id": "sample-msg-vertex-003",
            "sender": "university.careers@vertexfintech.com",
            "subject": "Recruitment Notification: Vertex FinTech Corp - Systems & Full Stack Analyst",
            "received_at": now - timedelta(hours=8),
            "source": "sample",
            "is_recruitment": True,
            "body": (
                f"Dear Placement Office,\n\n"
                f"Vertex FinTech Corp invites applications for Systems & Full Stack Analyst (Batch 2027).\n\n"
                f"Company: Vertex FinTech Corp\n"
                f"Role: Systems & Full Stack Analyst\n"
                f"Package: 10.2 LPA\n"
                f"Job Description: Develop low-latency payment APIs, reconciliation pipelines, and compliance dashboards.\n\n"
                f"Eligibility Criteria:\n"
                f"- Eligible Departments: All departments except Civil Engineering\n"
                f"- Graduation Batch: 2027\n"
                f"- Academic Percentage: Minimum 70% in both 10th and 12th\n"
                f"- Minimum CGPA: 7.0\n"
                f"- Backlogs: Maximum one active backlog\n"
                f"- Required Skills: Python or Java and SQL\n"
                f"- Only unplaced students are eligible\n\n"
                f"Important Dates:\n"
                f"- Registration Deadline: {d3_deadline}\n"
                f"- Recruitment Date: {d3_date}\n"
                f"- Time: 11:00 AM\n"
                f"- Venue: Innovation Block Lab 204\n"
                f"- Selection Process: Technical MCQ + Coding, System Design Interview, HR Round\n\n"
                f"Contact: university.careers@vertexfintech.com\n"
                f"Thanks,\nVertex FinTech Campus Recruitment"
            ),
        },
        {
            "message_id": "sample-msg-quantumedge-004",
            "sender": "hr@quantumedge.ai",
            "subject": "Tentative Hiring Inquiry: QuantumEdge Labs - AI Research Intern",
            "received_at": now - timedelta(hours=12),
            "source": "sample",
            "is_recruitment": True,
            "body": (
                f"Hi Placement Coordinator,\n\n"
                f"We at QuantumEdge Labs are exploring hiring a few students for an AI Research Intern role.\n"
                f"The stipend/CTC is yet to be finalized by leadership. We are thinking of CSE or AI&ML students "
                f"with strong academic standing (maybe 7.5 or 8.0 CGPA, not finalized yet).\n\n"
                f"We haven't locked down the registration deadline or interview date yet, possibly sometime next month.\n"
                f"Please review and let us know if your placement cell would like to proceed.\n\n"
                f"Contact: hr@quantumedge.ai\n"
                f"Best,\nQuantumEdge Recruiting"
            ),
        },
        {
            "message_id": "sample-msg-apexcore-update-005",
            "sender": "recruiting@apexcore.tech",
            "subject": "UPDATE: Revised Eligibility Criteria for ApexCore Technologies - Backend Engineer Drive",
            "received_at": now - timedelta(hours=1),
            "source": "sample",
            "is_recruitment": True,
            "body": (
                f"Dear Placement Coordinator,\n\n"
                f"This is a follow-up update regarding our upcoming ApexCore Technologies - Backend Engineer recruitment drive.\n\n"
                f"To widen student participation, we have revised our eligibility requirements as follows:\n"
                f"- Updated Minimum CGPA: 7.5 (previously 8.0)\n"
                f"- Eligible Departments: CSE, IT, AI&DS, AI&ML\n"
                f"- Batch: 2027\n"
                f"- Maximum Active Backlogs: 0\n"
                f"- Required Skills: Python or Java\n"
                f"- Registration Deadline: {d5_deadline}\n"
                f"- Recruitment Date: {d5_date}\n"
                f"- Time: 10:30 AM\n"
                f"- Venue: Auditorium Hall B\n\n"
                f"Please recalculate eligible students and notify newly eligible candidates.\n"
                f"Contact: recruiting@apexcore.tech\n"
                f"Regards,\nApexCore Talent Team"
            ),
        },
        {
            "message_id": "sample-msg-newsletter-006",
            "sender": "events@ieee-campus-chapter.org",
            "subject": "Weekly Tech Digest: Annual Robotics Symposium & Guest Lecture Schedule",
            "received_at": now - timedelta(days=1),
            "source": "sample",
            "is_recruitment": False,
            "body": (
                "Hello Faculty and Coordinators,\n\n"
                "Please share the schedule for next week's Annual Robotics Symposium and student poster exhibition. "
                "Refreshments will be served in the Central Atrium at 4:00 PM.\n\n"
                "Best,\nIEEE Student Chapter"
            ),
        },
    ]


def generate_synthetic_students(count: int = 110) -> list[dict]:
    rng = random.Random(2027)
    students: list[dict] = []

    # Guaranteed realistic synthetic demo student requested in specification
    students.append(
        {
            "student_code": "STU-2027-001",
            "reg_number": "23AIDS001",
            "name": "Akshaya B",
            "email": "akshaya.b@example.com",
            "department": "AI&DS",
            "graduation_year": 2027,
            "cgpa": 8.29,
            "tenth_percentage": 92.4,
            "twelfth_percentage": 90.8,
            "active_backlogs": 0,
            "skills": ["Python", "Java", "Machine Learning", "SQL", "FastAPI"],
            "placement_status": "unplaced",
            "placed_company": None,
            "registration_status": "not_registered",
            "is_authorized_recipient": True,
        }
    )

    # Second deterministic borderline student who becomes newly eligible when ApexCore lowers 8.0 -> 7.5
    students.append(
        {
            "student_code": "STU-2027-002",
            "reg_number": "23CSE002",
            "name": "Karthik Subramanian",
            "email": "karthik.s@example.com",
            "department": "CSE",
            "graduation_year": 2027,
            "cgpa": 7.72,
            "tenth_percentage": 85.0,
            "twelfth_percentage": 83.5,
            "active_backlogs": 0,
            "skills": ["Java", "Python", "React", "SQL"],
            "placement_status": "unplaced",
            "placed_company": None,
            "registration_status": "not_registered",
            "is_authorized_recipient": True,
        }
    )

    # Third student with missing academic field to showcase 'requires_review'
    students.append(
        {
            "student_code": "STU-2027-003",
            "reg_number": "23IT003",
            "name": "Divya Menon",
            "email": "divya.menon@example.com",
            "department": "IT",
            "graduation_year": 2027,
            "cgpa": None,
            "tenth_percentage": 88.0,
            "twelfth_percentage": None,
            "active_backlogs": 0,
            "skills": ["Python", "SQL", "JavaScript"],
            "placement_status": "unplaced",
            "placed_company": None,
            "registration_status": "not_registered",
            "is_authorized_recipient": True,
        }
    )

    dept_codes = {
        "CSE": "CSE",
        "IT": "IT",
        "AI&DS": "AIDS",
        "AI&ML": "AIML",
        "ECE": "ECE",
        "EEE": "EEE",
        "Mechanical": "MECH",
        "Civil": "CIV",
    }

    used_emails = {s["email"] for s in students}
    for idx in range(4, count + 1):
        dept = DEPARTMENTS[(idx - 1) % len(DEPARTMENTS)]
        first = FIRST_NAMES[(idx * 7) % len(FIRST_NAMES)]
        last = LAST_NAMES[(idx * 11) % len(LAST_NAMES)]
        name = f"{first} {last}"
        base_email = f"{first.lower()}.{last.lower()}.{idx:03d}@example.com"
        while base_email in used_emails:
            base_email = f"{first.lower()}.{idx}@example.com"
        used_emails.add(base_email)

        grad_year = 2027 if idx % 10 != 0 else 2026
        cgpa = round(rng.uniform(5.8, 9.65), 2)
        tenth = round(rng.uniform(62.0, 97.5), 1)
        twelfth = round(rng.uniform(60.0, 96.5), 1)

        # Introduce 2 additional students with missing data for realistic edge cases
        if idx in (48, 87):
            twelfth = None
        if idx == 65:
            cgpa = None

        backlog_roll = rng.random()
        if backlog_roll < 0.72:
            backlogs = 0
        elif backlog_roll < 0.90:
            backlogs = 1
        else:
            backlogs = rng.randint(2, 3)

        pool = TECH_SKILL_POOLS[dept]
        num_skills = rng.randint(3, min(5, len(pool)))
        skills = rng.sample(pool, num_skills)

        placed_roll = rng.random()
        if placed_roll < 0.16 and backlogs == 0 and (cgpa or 0) >= 7.2:
            placement_status = "placed"
            placed_company = rng.choice(["Infosys", "TCS Digital", "Zoho Corp", "Cognizant"])
        elif placed_roll < 0.19:
            placement_status = "opted_out"
            placed_company = None
        else:
            placement_status = "unplaced"
            placed_company = None

        prefix = "23" if grad_year == 2027 else "22"
        reg_number = f"{prefix}{dept_codes[dept]}{idx:03d}"

        students.append(
            {
                "student_code": f"STU-{grad_year}-{idx:03d}",
                "reg_number": reg_number,
                "name": name,
                "email": base_email,
                "department": dept,
                "graduation_year": grad_year,
                "cgpa": cgpa,
                "tenth_percentage": tenth,
                "twelfth_percentage": twelfth,
                "active_backlogs": backlogs,
                "skills": skills,
                "placement_status": placement_status,
                "placed_company": placed_company,
                "registration_status": "not_registered",
                "is_authorized_recipient": True,
            }
        )

    return students


def write_sample_data_files(students: list[dict], emails: list[dict]) -> None:
    sample_dir = Path(__file__).resolve().parent.parent.parent.parent / "sample_data"
    sample_dir.mkdir(parents=True, exist_ok=True)

    csv_path = sample_dir / "students_sample.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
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
            ],
        )
        writer.writeheader()
        for s in students:
            row = dict(s)
            row["skills"] = "|".join(s["skills"])
            writer.writerow({k: row.get(k) for k in writer.fieldnames})

    emails_path = sample_dir / "recruitment_emails_sample.json"
    serializable_emails = []
    for e in emails:
        item = dict(e)
        if isinstance(item.get("received_at"), datetime):
            item["received_at"] = item["received_at"].isoformat()
        serializable_emails.append(item)
    emails_path.write_text(json.dumps(serializable_emails, indent=2), encoding="utf-8")


def initialize_database(db: Session, write_samples: bool = True) -> None:
    """Idempotently seed coordinator user, app settings, integrations, 110 students, baseline drive, and 6 sample emails."""
    # 1. Default coordinator user
    email = settings.COORDINATOR_EMAIL.strip().lower()
    coordinator = db.query(User).filter_by(email=email).first()
    if not coordinator:
        db.add(
            User(
                email=email,
                full_name="Dr. Ananya Rao (Placement Coordinator)",
                role="coordinator",
                hashed_password=hash_password(settings.COORDINATOR_PASSWORD),
                is_active=True,
            )
        )

    elif settings.COORDINATOR_PASSWORD and not verify_password(settings.COORDINATOR_PASSWORD, coordinator.hashed_password):
        coordinator.hashed_password = hash_password(settings.COORDINATOR_PASSWORD)

    # 2. App settings defaults
    default_settings = {
        "execution_mode": settings.DEFAULT_EXECUTION_MODE,
        "autopilot_enabled": settings.DEFAULT_AUTOPILOT_ENABLED,
        "manual_completion_minutes": 45.0,
        "coordinator_name": "Dr. Ananya Rao",
        "pause_future_processing": False,
    }
    for key, val in default_settings.items():
        if not db.query(AppSetting).filter(AppSetting.key == key).first():
            db.add(AppSetting(key=key, value_json=val))

    # 3. Integration settings rows (never marked connected unless actually authorized/configured)
    integrations = [
        {
            "provider": "gemini",
            "display_name": "Gemini AI (Google GenAI SDK)",
            "is_connected": False,
            "status": "configured" if settings.gemini_configured else "disconnected",
            "scopes": ["generativelanguage.googleapis.com"],
            "last_operation_summary": "API key detected in environment" if settings.gemini_configured else "API key not configured; rule-based fallback active",
        },
        {
            "provider": "gmail",
            "display_name": "Gmail API",
            "is_connected": False,
            "status": "disconnected",
            "scopes": [
                "https://www.googleapis.com/auth/gmail.readonly",
                "https://www.googleapis.com/auth/gmail.send",
            ],
            "last_operation_summary": "Awaiting Google OAuth 2.0 authorization",
        },
        {
            "provider": "google_sheets",
            "display_name": "Google Sheets API",
            "is_connected": False,
            "status": "disconnected",
            "scopes": ["https://www.googleapis.com/auth/spreadsheets"],
            "last_operation_summary": "Awaiting Google OAuth 2.0 authorization",
        },
        {
            "provider": "google_forms",
            "display_name": "Google Forms API",
            "is_connected": False,
            "status": "disconnected",
            "scopes": [
                "https://www.googleapis.com/auth/forms.body",
                "https://www.googleapis.com/auth/forms.responses.readonly",
            ],
            "last_operation_summary": "Awaiting Google OAuth 2.0 authorization",
        },
        {
            "provider": "google_calendar",
            "display_name": "Google Calendar API",
            "is_connected": False,
            "status": "disconnected",
            "scopes": ["https://www.googleapis.com/auth/calendar.events"],
            "last_operation_summary": "Awaiting Google OAuth 2.0 authorization",
        },
    ]
    for item in integrations:
        existing = db.query(IntegrationSetting).filter(IntegrationSetting.provider == item["provider"]).first()
        if not existing:
            db.add(IntegrationSetting(**item))

    # 4. Seed 110 synthetic students if empty
    students_data = generate_synthetic_students(110)
    if db.query(Student).count() == 0:
        for s in students_data:
            db.add(Student(**s))
        db.flush()

    # 5. Seed baseline active drive ("ApexCore Technologies") so Scenario 5 (update 8.0 -> 7.5) and calendar conflict detection work immediately
    now = datetime.now(timezone.utc)
    if db.query(RecruitmentDrive).count() == 0:
        apex_deadline = now + timedelta(days=4)
        apex_date = (now + timedelta(days=9)).replace(hour=10, minute=30, second=0, microsecond=0)
        apex_drive = RecruitmentDrive(
            company_name="ApexCore Technologies",
            company_initials="AC",
            job_role="Backend Engineer",
            job_description="Build high-throughput distributed backend services in Python and Java.",
            salary_package="11.0 LPA",
            eligible_batches=[2027],
            eligible_departments=["CSE", "IT", "AI&DS", "AI&ML"],
            excluded_departments=[],
            min_cgpa=8.0,
            max_active_backlogs=0,
            required_skills=["Python", "Java"],
            allow_placed_students=False,
            no_restrictions=False,
            registration_deadline=apex_deadline,
            recruitment_date=apex_date,
            recruitment_time="10:30 AM",
            venue="Auditorium Hall B",
            contact_info="recruiting@apexcore.tech",
            selection_process=["Online Coding Round", "Technical Interview", "HR Round"],
            additional_requirements=["Unplaced students only"],
            source_evidence={"min_cgpa": "Baseline pre-seeded drive: Minimum CGPA 8.0"},
            missing_information=[],
            extraction_source="manual",
            workflow_status="active",
            execution_mode="sandbox",
            registration_form_url="/registrations?drive_id=1",
        )
        db.add(apex_drive)
        db.flush()

        # Evaluate eligibility for baseline drive using deterministic engine
        from app.services.eligibility_service import evaluate_drive_eligibility
        evaluate_drive_eligibility(db, apex_drive)

        # Add baseline calendar events for ApexCore so calendar & conflict detection have real events
        db.add(
            CalendarEvent(
                drive_id=apex_drive.id,
                title="ApexCore Technologies - Backend Engineer Drive",
                event_type="recruitment_drive",
                start_time=apex_date,
                end_time=apex_date + timedelta(hours=3),
                location="Auditorium Hall B",
                description="Campus placement drive for ApexCore Technologies (Min CGPA: 8.0)",
                source="sandbox_ics",
                approval_status="approved",
            )
        )
        db.add(
            CalendarEvent(
                drive_id=apex_drive.id,
                title="ApexCore Registration Deadline",
                event_type="registration_deadline",
                start_time=apex_deadline.replace(hour=17, minute=0, second=0, microsecond=0),
                end_time=apex_deadline.replace(hour=18, minute=0, second=0, microsecond=0),
                location="CampusPilot Portal",
                description="Final registration cutoff for ApexCore Technologies.",
                source="sandbox_ics",
                approval_status="approved",
            )
        )

    # 6. Seed 6 sample emails
    sample_emails = build_sample_emails(now)
    if db.query(RecruitmentEmail).count() == 0:
        for e in sample_emails:
            c_hash = compute_content_hash(e["sender"], e["subject"], e["body"])
            db.add(
                RecruitmentEmail(
                    message_id=e["message_id"],
                    content_hash=c_hash,
                    sender=e["sender"],
                    subject=e["subject"],
                    body=e["body"],
                    received_at=e["received_at"],
                    source=e["source"],
                    is_recruitment=e["is_recruitment"],
                    processed_status="unprocessed",
                    is_update_email=("UPDATE:" in e["subject"].upper()),
                )
            )

    if db.query(AuditLog).count() == 0:
        db.add(
            AuditLog(
                actor="System",
                action="Database initialized with synthetic dataset",
                tool_used="seed_service",
                execution_status="info",
                decision_explanation="Seeded 110 synthetic student records, 1 baseline drive (ApexCore Technologies), and 6 sample emails.",
            )
        )

    db.commit()
    if write_samples:
        write_sample_data_files(students_data, sample_emails)

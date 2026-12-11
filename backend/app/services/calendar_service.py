"""Calendar management, conflict detection, alternative slot suggestion, and ICS export."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CalendarEvent, EligibilityResult, RecruitmentDrive


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def detect_calendar_conflicts(
    db: Session,
    start_time: datetime,
    end_time: datetime,
    exclude_event_id: Optional[int] = None,
    drive_id: Optional[int] = None,
) -> dict[str, Any]:
    """Check for overlapping calendar events, identify affected students, and suggest free slots."""
    s_utc = _ensure_utc(start_time)
    e_utc = _ensure_utc(end_time)

    events = db.query(CalendarEvent).all()
    overlapping = []
    for ev in events:
        if exclude_event_id and ev.id == exclude_event_id:
            continue
        ev_s = _ensure_utc(ev.start_time)
        ev_e = _ensure_utc(ev.end_time)
        if s_utc < ev_e and e_utc > ev_s:
            overlapping.append(
                {
                    "event_id": ev.id,
                    "title": ev.title,
                    "drive_id": ev.drive_id,
                    "start_time": ev_s.isoformat(),
                    "end_time": ev_e.isoformat(),
                    "location": ev.location,
                }
            )

    affected_student_count = 0
    if overlapping and drive_id:
        other_drive_ids = [o["drive_id"] for o in overlapping if o.get("drive_id") and o["drive_id"] != drive_id]
        if other_drive_ids:
            current_eligible = {
                er.student_id
                for er in db.query(EligibilityResult).filter(
                    EligibilityResult.drive_id == drive_id,
                    EligibilityResult.status == "eligible",
                ).all()
            }
            other_eligible = {
                er.student_id
                for er in db.query(EligibilityResult).filter(
                    EligibilityResult.drive_id.in_(other_drive_ids),
                    EligibilityResult.status == "eligible",
                ).all()
            }
            affected_student_count = len(current_eligible.intersection(other_eligible))

    suggestions: list[dict[str, str]] = []
    if overlapping:
        duration = e_utc - s_utc
        # Propose next non-overlapping slots (+3 hours, +1 day same time, +2 days same time)
        candidates = [
            e_utc + timedelta(minutes=30),
            s_utc + timedelta(days=1),
            s_utc + timedelta(days=2),
        ]
        for cand_start in candidates:
            cand_end = cand_start + duration
            cand_clash = any(
                cand_start < _ensure_utc(ev.end_time) and cand_end > _ensure_utc(ev.start_time)
                for ev in events
                if not (exclude_event_id and ev.id == exclude_event_id)
            )
            if not cand_clash:
                suggestions.append(
                    {
                        "start_time": cand_start.isoformat(),
                        "end_time": cand_end.isoformat(),
                        "label": cand_start.strftime("%b %d, %Y %I:%M %p UTC"),
                    }
                )

    return {
        "has_conflict": len(overlapping) > 0,
        "overlapping_events": overlapping,
        "affected_student_count": affected_student_count,
        "suggested_alternatives": suggestions,
    }


def generate_ics_file(event: CalendarEvent) -> str:
    """Create a standard RFC 5545 .ics calendar file in sandbox_exports and return its relative filename."""
    s_utc = _ensure_utc(event.start_time).strftime("%Y%m%dT%H%M%SZ")
    e_utc = _ensure_utc(event.end_time).strftime("%Y%m%dT%H%M%SZ")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    uid = f"campuspilot-event-{event.id}@campus-demo.edu"

    safe_title = (event.title or "Recruitment Event").replace("\n", " ")
    safe_loc = (event.location or "TBD").replace("\n", " ")
    safe_desc = (event.description or "").replace("\n", "\\n")

    ics_content = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//CampusPilot AI//Placement Automation//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{stamp}\r\n"
        f"DTSTART:{s_utc}\r\n"
        f"DTEND:{e_utc}\r\n"
        f"SUMMARY:{safe_title}\r\n"
        f"LOCATION:{safe_loc}\r\n"
        f"DESCRIPTION:{safe_desc}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    filename = f"event_{event.id}.ics"
    target = settings.sandbox_exports_dir / filename
    target.write_text(ics_content, encoding="utf-8")
    return filename


def create_drive_calendar_events(
    db: Session,
    drive: RecruitmentDrive,
    external_event_id: Optional[str] = None,
    source: str = "sandbox_ics",
) -> dict[str, Any]:
    """Create or update recruitment & deadline calendar events with conflict detection."""
    now = datetime.now(timezone.utc)
    rec_start = _ensure_utc(drive.recruitment_date) if drive.recruitment_date else (now + timedelta(days=7)).replace(hour=10, minute=0, second=0, microsecond=0)
    rec_end = rec_start + timedelta(hours=3)

    conflicts = detect_calendar_conflicts(db, rec_start, rec_end, drive_id=drive.id)

    event = CalendarEvent(
        drive_id=drive.id,
        title=f"{drive.company_name} - {drive.job_role}",
        event_type="recruitment_drive",
        start_time=rec_start,
        end_time=rec_end,
        location=drive.venue or "Campus Placement Block",
        description=f"Package: {drive.salary_package or 'TBD'} | Min CGPA: {drive.min_cgpa or 'None'}",
        source=source,
        external_event_id=external_event_id,
        has_conflict=conflicts["has_conflict"],
        conflict_details=conflicts if conflicts["has_conflict"] else None,
        approval_status="pending_approval" if conflicts["has_conflict"] else "approved",
    )
    db.add(event)
    db.flush()

    ics_filename = generate_ics_file(event)
    event.ics_file_path = f"/api/calendar/{event.id}/ics"
    drive.sandbox_ics_path = event.ics_file_path

    # Also add deadline event if specified
    if drive.registration_deadline:
        dl_start = _ensure_utc(drive.registration_deadline).replace(hour=17, minute=0, second=0, microsecond=0)
        dl_end = dl_start + timedelta(hours=1)
        dl_ev = CalendarEvent(
            drive_id=drive.id,
            title=f"{drive.company_name} Registration Deadline",
            event_type="registration_deadline",
            start_time=dl_start,
            end_time=dl_end,
            location="CampusPilot Registration Portal",
            description=f"Last date to register for {drive.company_name} ({drive.job_role}).",
            source=source,
            approval_status="approved",
        )
        db.add(dl_ev)
        db.flush()
        dl_ev.ics_file_path = f"/api/calendar/{dl_ev.id}/ics"
        generate_ics_file(dl_ev)

    db.flush()
    return {
        "event_id": event.id,
        "ics_url": event.ics_file_path,
        "ics_filename": ics_filename,
        "conflict": conflicts,
    }

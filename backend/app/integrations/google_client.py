"""Real-world Google OAuth 2.0 and Gmail, Sheets, Forms, Calendar API adapters."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.utils import parseaddr
from html.parser import HTMLParser
import re
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AppSetting, IntegrationSetting, OAuthCredentials, RecruitmentDrive, RecruitmentEmail, WorkflowRun
from app.utils.security import decrypt_token_blob, encrypt_token_blob


SCOPE_PREFIX = "https://www.googleapis.com/auth/"
PROVIDER_SCOPES = {
    "gmail": {"gmail.readonly"},
    "gmail_send": {"gmail.send"},
    "google_sheets": {"spreadsheets"},
    "google_forms": {"forms.body", "forms.responses.readonly"},
    "google_calendar": {"calendar.events"},
}


def _get_oauth_flow(state: str, verifier: str, provider: str):
    if not settings.google_oauth_configured:
        raise ValueError("Configure GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET first.")
    if provider not in PROVIDER_SCOPES:
        raise ValueError("Unknown Google permission group.")
    from google_auth_oauthlib.flow import Flow

    configuration = {"web": {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
    }}
    scopes = [SCOPE_PREFIX + name for name in sorted(PROVIDER_SCOPES[provider] | {"gmail.readonly"})]
    return Flow.from_client_config(configuration, scopes=scopes, state=state,
                                   code_verifier=verifier, redirect_uri=settings.GOOGLE_REDIRECT_URI)


def build_google_auth_url(state: str, verifier: str, provider: str) -> str:
    url, _ = _get_oauth_flow(state, verifier, provider).authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent select_account")
    return url


def exchange_google_code(db: Session, code: str, state: str, verifier: str, provider: str) -> dict:
    from googleapiclient.discovery import build
    flow = _get_oauth_flow(state, verifier, provider)
    # Google may return additional previously granted scopes with incremental consent.
    flow.oauth2session.scope = None
    result = flow.fetch_token(code=code, timeout=20)
    creds = flow.credentials
    raw_scopes = result.get("scope", [])
    scopes = sorted(set(raw_scopes.split() if isinstance(raw_scopes, str) else raw_scopes))
    if not creds.refresh_token or SCOPE_PREFIX + "gmail.readonly" not in scopes:
        raise ValueError("Gmail read permission and offline access are required.")
    profile = build("gmail", "v1", credentials=creds).users().getProfile(userId="me").execute()
    email = profile.get("emailAddress", "").lower()
    if not email:
        raise ValueError("Google did not return an account address.")
    gmail = db.query(IntegrationSetting).filter_by(provider="gmail").one()
    binding = db.query(AppSetting).filter_by(key="google_account_binding").first()
    if binding and binding.value_json != email:
        raise ValueError("This workspace is bound to a different Gmail account. Use a separate database for a different account.")
    if not binding:
        db.add(AppSetting(key="google_account_binding", value_json=email))
    if gmail.account_email and gmail.account_email != email:
        raise ValueError("Use the same Google account for incremental consent.")
    encrypted = encrypt_token_blob({"token": creds.token, "refresh_token": creds.refresh_token,
                                    "expiry": creds.expiry.isoformat() if creds.expiry else None,
                                    "scopes": scopes})
    authorization = db.get(OAuthCredentials, "google")
    if not authorization:
        authorization = OAuthCredentials(provider="google", account_email=email, encrypted_payload=encrypted)
        db.add(authorization)
    else:
        authorization.encrypted_payload = encrypted
    for row in db.query(IntegrationSetting).filter(IntegrationSetting.provider.in_(PROVIDER_SCOPES)).all():
        permitted = all(SCOPE_PREFIX + scope in scopes for scope in PROVIDER_SCOPES[row.provider])
        row.is_connected = permitted
        row.status = "connected" if permitted else "insufficient_permissions"
        row.account_email = email
        row.token_data_encrypted = None
        row.last_error = None
    record_google_success(db, "gmail", "Google verified the connected Gmail profile")
    db.commit()
    return {"connected": True, "account_email": email}


def get_google_grant(db: Session):
    authorization = db.get(OAuthCredentials, "google")
    if authorization:
        return decrypt_token_blob(authorization.encrypted_payload)
    # Retain read compatibility for an authorization saved before the dedicated credential table.
    gmail = db.query(IntegrationSetting).filter_by(provider="gmail").first()
    return decrypt_token_blob(gmail.token_data_encrypted) if gmail else None


def get_google_credentials(db: Session, provider: str = "gmail"):
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    row = db.query(IntegrationSetting).filter_by(provider="gmail").first()
    authorization = db.get(OAuthCredentials, "google")
    data = get_google_grant(db)
    if not data:
        if authorization or (row and row.token_data_encrypted):
            raise RuntimeError("Google credentials could not be decrypted. Reconnect Google.")
        return None
    required = {SCOPE_PREFIX + name for name in PROVIDER_SCOPES[provider]}
    if not required.issubset(data["scopes"]):
        raise RuntimeError(f"Missing Google permission for {provider}. Authorize it in Integrations.")
    creds = Credentials(token=data["token"], refresh_token=data["refresh_token"],
                        token_uri="https://oauth2.googleapis.com/token", client_id=settings.GOOGLE_CLIENT_ID,
                        client_secret=settings.GOOGLE_CLIENT_SECRET, scopes=data["scopes"],
                        expiry=datetime.fromisoformat(data["expiry"]).replace(tzinfo=None) if data["expiry"] else None)
    if not creds.valid:
        try:
            creds.refresh(Request())
        except RefreshError as exc:
            row.status = "expired"
            row.last_error = "Google authorization could not be refreshed. Reconnect Google."
            db.commit()
            raise RuntimeError(row.last_error) from exc
        data.update(token=creds.token, refresh_token=creds.refresh_token,
                    expiry=creds.expiry.isoformat() if creds.expiry else None)
        if authorization:
            authorization.encrypted_payload = encrypt_token_blob(data)
        else:
            row.token_data_encrypted = encrypt_token_blob(data)
        row.status = "connected"
        row.last_error = None
        db.commit()
    return creds


def disconnect_google_provider(db: Session, provider: str) -> None:
    authorization = db.get(OAuthCredentials, "google")
    if authorization:
        db.delete(authorization)
    for key, value in (("autopilot_enabled", False), ("pause_future_processing", True)):
        setting = db.query(AppSetting).filter_by(key=key).first()
        if setting:
            setting.value_json = value
    targets = ["gmail", "google_sheets", "google_forms", "google_calendar"]
    for p in targets:
        row = db.query(IntegrationSetting).filter(IntegrationSetting.provider == p).first()
        if row:
            row.is_connected = False
            row.status = "disconnected"
            row.account_email = None
            row.token_data_encrypted = None
            row.last_error = None
            row.last_operation_summary = "Disconnected by coordinator"
    db.commit()


def test_integration_connection(db: Session, provider: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    row = db.query(IntegrationSetting).filter(IntegrationSetting.provider == provider).first()
    if not row:
        return {"ok": False, "error": f"Unknown provider {provider}"}

    if provider == "gemini":
        if not settings.gemini_configured:
            row.is_connected = False
            row.status = "disconnected"
            row.last_tested_at = now
            row.last_error = "GEMINI_API_KEY is not set in environment."
            db.commit()
            return {"ok": False, "status": "disconnected", "message": row.last_error}
        try:
            from google import genai
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            resp = client.models.generate_content(model=settings.GEMINI_MODEL, contents="Reply with OK")
            row.is_connected = True
            row.status = "connected"
            row.last_tested_at = now
            row.last_operation_at = now
            row.last_operation_summary = f"Gemini live test succeeded ({settings.GEMINI_MODEL})"
            row.last_error = None
            db.commit()
            return {"ok": True, "status": "connected", "message": f"Gemini responded: {resp.text.strip()[:40]}"}
        except Exception as exc:
            row.is_connected = False
            row.status = "error"
            row.last_tested_at = now
            row.last_error = str(exc)
            db.commit()
            return {"ok": False, "status": "error", "message": str(exc)}

    try:
        creds = get_google_credentials(db, provider)
    except RuntimeError as exc:
        return {"ok": False, "status": row.status, "message": str(exc)}
    if not creds:
        row.is_connected = False
        row.status = "disconnected"
        row.last_tested_at = now
        row.last_error = "Not authorized. Connect Google OAuth 2.0 first."
        db.commit()
        return {"ok": False, "status": "disconnected", "message": row.last_error}

    try:
        from googleapiclient.discovery import build
        if provider == "gmail":
            service = build("gmail", "v1", credentials=creds)
            profile = service.users().getProfile(userId="me").execute()
            msg = f"Gmail verified for {profile['emailAddress']}" if profile.get("emailAddress") else None
        elif provider == "google_calendar":
            service = build("calendar", "v3", credentials=creds)
            cal = service.events().list(calendarId="primary", maxResults=1).execute()
            msg = "Calendar events API verified" if cal.get("kind") == "calendar#events" else None
        elif provider == "google_sheets":
            drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.google_sheet_id.is_not(None)).first()
            if not drive:
                return {"ok": False, "status": "authorized", "message": "Run an authorized workflow to create a sheet before testing read-back."}
            sheet = build("sheets", "v4", credentials=creds).spreadsheets().get(spreadsheetId=drive.google_sheet_id).execute()
            msg = "Google Sheets read-back verified" if sheet.get("spreadsheetId") == drive.google_sheet_id else None
        elif provider == "google_forms":
            drive = db.query(RecruitmentDrive).filter(RecruitmentDrive.google_form_id.is_not(None)).first()
            if not drive:
                return {"ok": False, "status": "authorized", "message": "Run an authorized workflow to create a form before testing read-back."}
            form = build("forms", "v1", credentials=creds).forms().get(formId=drive.google_form_id).execute()
            msg = "Google Forms read-back verified" if form.get("formId") == drive.google_form_id else None
        else:
            msg = "Verified"

        if not msg:
            raise RuntimeError("Google returned an unexpected response.")
        row.is_connected = True
        row.status = "connected"
        row.last_tested_at = now
        row.last_operation_at = now
        row.last_operation_summary = msg
        row.last_error = None
        db.commit()
        return {"ok": True, "status": "connected", "message": msg}
    except Exception as exc:
        row.status = "error"
        row.last_tested_at = now
        row.last_error = str(exc)
        db.commit()
        return {"ok": False, "status": "error", "message": str(exc)}


# --- Genuine Google API Adapters ---

def record_google_success(db: Session, provider: str, summary: str) -> None:
    row = db.query(IntegrationSetting).filter_by(provider=provider).first()
    if row:
        row.last_operation_at = datetime.now(timezone.utc)
        row.last_operation_summary = summary
        row.last_error = None


def gmail_fetch_recruitment_emails(db: Session, since: datetime) -> list[dict[str, Any]]:
    creds = get_google_credentials(db, "gmail")
    if not creds:
        raise RuntimeError("Connect Gmail from Integrations first.")
    from googleapiclient.discovery import build

    service = build("gmail", "v1", credentials=creds)
    users = service.users()
    keywords = [re.sub(r'[^a-zA-Z0-9\s-]', '', word).strip()
                for word in settings.GMAIL_RECRUITMENT_KEYWORDS.split(",")]
    terms = " ".join(f'"{word}"' for word in keywords if word)
    if not terms:
        raise RuntimeError("Configure at least one Gmail recruitment keyword.")
    query = f'in:inbox after:{int(since.timestamp()) - 1} {{{terms}}}'
    kwargs = {}
    if settings.GMAIL_RECRUITMENT_LABEL:
        labels = users.labels().list(userId="me").execute().get("labels", [])
        ids = [label["id"] for label in labels if label["name"] == settings.GMAIL_RECRUITMENT_LABEL]
        if not ids:
            raise RuntimeError("The configured Gmail label does not exist.")
        kwargs["labelIds"] = ids

    known = {value for (value,) in db.query(RecruitmentEmail.message_id).filter_by(source="gmail")}
    messages = users.messages()
    parsed = []
    cursor = None
    while True:
        page = messages.list(userId="me", q=query, maxResults=100, pageToken=cursor, **kwargs).execute()
        for ref in page.get("messages", []):
            if ref["id"] in known:
                continue
            full = messages.get(userId="me", id=ref["id"], format="full").execute()
            received = datetime.fromtimestamp(int(full["internalDate"]) / 1000, timezone.utc)
            if received < since:
                continue
            payload = full.get("payload", {})
            headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
            parsed.append({"message_id": full["id"], "thread_id": full.get("threadId"),
                           "sender": parseaddr(headers.get("from", ""))[1].lower(),
                           "subject": headers.get("subject", "(No Subject)")[:500],
                           "body": (_extract_gmail_body(payload) or full.get("snippet", ""))[:50000],
                           "received_at": received})
        cursor = page.get("nextPageToken")
        if not cursor:
            record_google_success(db, "gmail", "Queried scoped recruitment messages")
            return sorted(parsed, key=lambda item: item["received_at"])


class _EmailHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"style", "script", "head"}:
            self.hidden += 1
        if tag in {"br", "div", "p", "li", "tr", "hr"} and not self.hidden:
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in {"style", "script", "head"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, text):
        if not self.hidden:
            self.chunks.append(text)


def _extract_gmail_body(payload: dict[str, Any]) -> str:
    plain, html = [], []

    def collect(part):
        if part.get("filename"):
            return
        mime = part.get("mimeType")
        data = part.get("body", {}).get("data")
        if mime in {"text/plain", "text/html"} and data:
            decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
            (plain if mime == "text/plain" else html).append(decoded.decode("utf-8", errors="replace"))
        for child in part.get("parts", []):
            collect(child)
    collect(payload)
    if plain:
        return "\n".join(plain)
    parser = _EmailHTML()
    parser.feed("\n".join(html))
    return "".join(parser.chunks).strip()


def gmail_send_message(db: Session, to_email: str, subject: str, body: str) -> str:
    creds = get_google_credentials(db, "gmail_send")
    if not creds:
        raise RuntimeError("Gmail is not connected via Google OAuth 2.0.")
    from googleapiclient.discovery import build

    service = build("gmail", "v1", credentials=creds)
    mime = MIMEText(body)
    mime["to"] = to_email
    mime["subject"] = subject
    raw = base64.urlsafe_b64encode(mime.as_bytes()).decode("ascii")
    sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()
    if not sent.get("id"):
        raise RuntimeError("Gmail did not return a message ID.")
    record_google_success(db, "gmail", "Gmail accepted a notification")
    return sent["id"]


TRACKER_TABS = ("Recruitment Drives", "Eligibility Results", "Registrations", "Notification History", "Workflow Logs")
FORM_QUESTIONS = ("Student Full Name", "Registration Number", "Email Address", "Department", "Current CGPA",
                  "Will you participate? (Yes/No)")


def sheets_sync_tracker(db: Session) -> dict[str, str]:
    from googleapiclient.discovery import build
    from app.models import AppSetting, AuditLog, EligibilityResult, Notification, Registration, Student

    creds = get_google_credentials(db, "google_sheets")
    if not creds:
        raise RuntimeError("Authorize Google Sheets from Integrations.")
    spreadsheets = build("sheets", "v4", credentials=creds).spreadsheets()
    tracker = db.query(AppSetting).filter_by(key="google_tracker").first()
    if not tracker:
        created = spreadsheets.create(body={"properties": {"title": "CampusPilot AI \u2013 Placement Tracker"},
                                           "sheets": [{"properties": {"title": tab, "sheetId": i + 1}}
                                                      for i, tab in enumerate(TRACKER_TABS)]},
                                      fields="spreadsheetId,spreadsheetUrl").execute()
        if not created.get("spreadsheetId") or not created.get("spreadsheetUrl"):
            raise RuntimeError("Google Sheets creation could not be verified.")
        tracker = AppSetting(key="google_tracker", value_json={"spreadsheet_id": created["spreadsheetId"],
                                                               "spreadsheet_url": created["spreadsheetUrl"]})
        db.add(tracker)
        db.commit()
    resource = tracker.value_json
    drives = db.query(RecruitmentDrive).filter_by(execution_mode="live").order_by(RecruitmentDrive.id).all()
    ids = [drive.id for drive in drives]
    eligible = db.query(EligibilityResult, Student).join(Student).filter(EligibilityResult.drive_id.in_(ids)).order_by(
        EligibilityResult.drive_id, EligibilityResult.student_id).all()
    registrations = db.query(Registration).filter(Registration.drive_id.in_(ids)).order_by(Registration.id).all()
    notifications = db.query(Notification).filter(Notification.drive_id.in_(ids)).order_by(Notification.id).all()
    logs = db.query(AuditLog).join(WorkflowRun, AuditLog.workflow_run_id == WorkflowRun.id).filter(
        WorkflowRun.execution_mode == "live").order_by(AuditLog.id).all()
    tables = [
        [["Drive ID", "Company", "Role", "Recruitment Date", "Deadline", "Eligible", "Registered", "Status"]] +
        [[d.id, d.company_name, d.job_role, str(d.recruitment_date or ""), str(d.registration_deadline or ""),
          sum(result.status == "eligible" and result.drive_id == d.id for result, _ in eligible),
          sum(reg.approval_status == "approved" and reg.drive_id == d.id for reg in registrations), d.workflow_status] for d in drives],
        [["Drive ID", "Registration Number", "Department", "Decision"]] +
        [[r.drive_id, student.reg_number, student.department, r.status] for r, student in eligible],
        [["Registration ID", "Drive ID", "Registration Number", "Status"]] +
        [[r.id, r.drive_id, r.reg_number, r.approval_status] for r in registrations],
        [["Notification ID", "Drive ID", "Type", "Status", "Gmail Message ID"]] +
        [[n.id, n.drive_id, n.notification_type, n.status, n.external_message_id or ""] for n in notifications],
        [["Log ID", "Workflow ID", "Tool", "Status", "External resource ID"]] +
        [[log.id, log.workflow_run_id, log.tool_used or "", log.execution_status, log.external_resource_id or ""] for log in logs],
    ]
    metadata = spreadsheets.get(spreadsheetId=resource["spreadsheet_id"],
                                fields="spreadsheetId,sheets(properties(sheetId,title,gridProperties))").execute()
    by_title = {sheet["properties"]["title"]: sheet["properties"] for sheet in metadata["sheets"]}
    requests = []
    for tab, rows in zip(TRACKER_TABS, tables):
        props = by_title[tab]
        size = max(len(rows), props["gridProperties"]["rowCount"])
        if size > props["gridProperties"]["rowCount"]:
            requests.append({"updateSheetProperties": {"properties": {"sheetId": props["sheetId"],
                                                                         "gridProperties": {"rowCount": size}},
                                                      "fields": "gridProperties.rowCount"}})
        requests.append({"updateCells": {"range": {"sheetId": props["sheetId"], "startRowIndex": 0,
                                                    "endRowIndex": size, "startColumnIndex": 0,
                                                    "endColumnIndex": len(rows[0])},
                                         "fields": "userEnteredValue",
                                         "rows": [{"values": [{"userEnteredValue": (
                                             {"numberValue": value} if isinstance(value, int) else {"stringValue": str(value)}
                                         )} for value in row]} for row in rows]}})
    result = spreadsheets.batchUpdate(spreadsheetId=resource["spreadsheet_id"],
                                      body={"requests": requests}).execute()
    if result.get("spreadsheetId") != resource["spreadsheet_id"] or len(result.get("replies", [])) != len(requests):
        raise RuntimeError("Google Sheets did not confirm the tracker update.")
    record_google_success(db, "google_sheets", "Google verified the placement tracker update")
    return resource


def forms_create_registration_form(db: Session, drive: RecruitmentDrive) -> dict[str, str]:
    from googleapiclient.discovery import build

    creds = get_google_credentials(db, "google_forms")
    if not creds:
        raise RuntimeError("Authorize Google Forms from Integrations.")
    forms = build("forms", "v1", credentials=creds).forms()
    form_id = drive.google_form_id
    if not form_id:
        created = forms.create(body={"info": {"title": f"{drive.company_name} - {drive.job_role} Registration"}},
                               unpublished=True).execute()
        form_id = drive.google_form_id = created["formId"]
        db.commit()
    metadata = forms.get(formId=form_id).execute()
    titles = [item.get("title") for item in metadata.get("items", [])]
    if not titles:
        batch = [{"updateFormInfo": {"info": {"description": "Campus placement drive registration"},
                                     "updateMask": "description"}}]
        for index, title in enumerate(FORM_QUESTIONS):
            question = {"required": True, "textQuestion": {"paragraph": False}}
            batch.append({"createItem": {"item": {"title": title, "questionItem": {"question": question}},
                                         "location": {"index": index}}})
        forms.batchUpdate(formId=form_id, body={"requests": batch}).execute()
    forms.setPublishSettings(formId=form_id, body={
        "publishSettings": {"publishState": {"isPublished": True, "isAcceptingResponses": True}},
        "updateMask": "publishState",
    }).execute()
    metadata = forms.get(formId=form_id).execute()
    state = metadata.get("publishSettings", {}).get("publishState", {})
    if (metadata.get("formId") != form_id or not metadata.get("responderUri")
        or not state.get("isPublished") or not state.get("isAcceptingResponses")
        or [item.get("title") for item in metadata.get("items", [])] != list(FORM_QUESTIONS)):
        raise RuntimeError("Google Forms did not confirm publishing and the required questions.")
    record_google_success(db, "google_forms", "Google verified the published form and its questions")
    return {"form_id": form_id, "responder_uri": metadata["responderUri"]}


def forms_fetch_responses(db: Session, form_id: str) -> list[dict[str, Any]]:
    from googleapiclient.discovery import build

    creds = get_google_credentials(db, "google_forms")
    if not creds:
        raise RuntimeError("Authorize Google Forms from Integrations.")
    forms = build("forms", "v1", credentials=creds).forms()
    metadata = forms.get(formId=form_id).execute()
    fields = {item["questionItem"]["question"]["questionId"]: item["title"]
              for item in metadata.get("items", []) if item.get("questionItem", {}).get("question", {}).get("questionId")}
    all_responses = []
    cursor = None
    while True:
        response = forms.responses().list(formId=form_id, pageToken=cursor).execute()
        for item in response.get("responses", []):
            answers = {}
            for key, value in item.get("answers", {}).items():
                parts = value.get("textAnswers", {}).get("answers", [])
                if key in fields and parts:
                    answers[fields[key]] = parts[0].get("value", "")
            all_responses.append({"response_id": item["responseId"], "answers": answers})
        cursor = response.get("nextPageToken")
        if not cursor:
            record_google_success(db, "google_forms", "Read Google Forms responses")
            return all_responses


def calendar_check_conflicts(db: Session, drive: RecruitmentDrive) -> list[dict[str, str]]:
    from googleapiclient.discovery import build
    from zoneinfo import ZoneInfo
    from datetime import time

    creds = get_google_credentials(db, "google_calendar")
    if not creds:
        raise RuntimeError("Authorize Calendar from Integrations.")
    zone = ZoneInfo(settings.APP_TIMEZONE)
    recorded = drive.recruitment_date
    if drive.recruitment_time:
        start = recorded if recorded.tzinfo else recorded.replace(tzinfo=timezone.utc)
        end = start + timedelta(hours=3)
    else:
        start = datetime.combine(recorded.date(), time.min, zone)
        end = start + timedelta(days=1)
    events = build("calendar", "v3", credentials=creds).events()
    conflicts = []
    cursor = None
    while True:
        response = events.list(calendarId="primary", timeMin=start.isoformat(), timeMax=end.isoformat(),
                               singleEvents=True, pageToken=cursor).execute()
        conflicts.extend({"id": item["id"], "summary": item.get("summary", "Busy")}
                         for item in response.get("items", [])
                         if item["id"] not in {drive.google_calendar_event_id, f"ca{drive.id:032x}", f"cb{drive.id:032x}"}
                         and item.get("transparency") != "transparent" and item.get("status") != "cancelled")
        cursor = response.get("nextPageToken")
        if not cursor:
            return conflicts


def calendar_create_or_update_event(db: Session, drive: RecruitmentDrive) -> dict[str, str]:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from zoneinfo import ZoneInfo

    creds = get_google_credentials(db, "google_calendar")
    if not creds or not drive.recruitment_date:
        raise RuntimeError("Authorize Calendar and provide a recruitment date.")
    events = build("calendar", "v3", credentials=creds).events()
    tz = ZoneInfo(settings.APP_TIMEZONE)
    recorded = drive.recruitment_date
    if drive.recruitment_time:
        start = (recorded if recorded.tzinfo else recorded.replace(tzinfo=timezone.utc)).astimezone(tz)
        window = {"start": {"dateTime": start.isoformat()},
                  "end": {"dateTime": (start + timedelta(hours=3)).isoformat()}}
    else:
        day = recorded.date()
        window = {"start": {"date": day.isoformat()},
                  "end": {"date": (day + timedelta(days=1)).isoformat()}}
    def upsert(event_id: str, event_body: dict, purpose: str) -> dict:
        private = {"campusPilotDrive": str(drive.id), "campusPilotPurpose": purpose}
        body = {**event_body, "extendedProperties": {"private": private}}
        try:
            previous = events.get(calendarId="primary", eventId=event_id).execute()
        except HttpError as exc:
            if exc.resp.status != 404:
                raise
            result = events.insert(calendarId="primary", body={**body, "id": event_id}, sendUpdates="none").execute()
        else:
            owner = previous.get("extendedProperties", {}).get("private", {})
            if owner.get("campusPilotDrive") != str(drive.id) or owner.get("campusPilotPurpose", "recruitment") != purpose:
                raise RuntimeError("Calendar event ownership does not match this CampusPilot drive.")
            result = events.patch(calendarId="primary", eventId=event_id, body=body, sendUpdates="none").execute()
        if result.get("id") != event_id or not result.get("htmlLink"):
            raise RuntimeError("Calendar did not confirm the event and its link.")
        return result

    event_id = drive.google_calendar_event_id or f"ca{drive.id:032x}"
    description = (f"Registration deadline: {drive.registration_deadline or 'Unspecified'}\n"
                   f"Registration URL: {drive.registration_form_url or 'Unspecified'}")
    event = upsert(event_id, {"summary": f"{drive.company_name} - {drive.job_role}",
                             "location": drive.venue or "", "description": description, **window}, "recruitment")
    result = {"event_id": event_id, "calendar_url": event["htmlLink"]}
    if drive.registration_deadline:
        deadline = drive.registration_deadline
        day = (deadline if deadline.tzinfo else deadline.replace(tzinfo=timezone.utc)).astimezone(tz).date()
        recruitment_day = start.date() if drive.recruitment_time else recorded.date()
        if day < recruitment_day:
            reminder_id = f"cb{drive.id:032x}"
            reminder = upsert(reminder_id, {"summary": f"{drive.company_name} registration deadline",
                                          "description": description, "start": {"date": day.isoformat()},
                                          "end": {"date": (day + timedelta(days=1)).isoformat()}}, "deadline")
            result.update(deadline_event_id=reminder_id, deadline_calendar_url=reminder["htmlLink"])
    record_google_success(db, "google_calendar", "Google verified the CampusPilot calendar update")
    return result

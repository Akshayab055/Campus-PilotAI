# Google OAuth and live demonstration

## Create the Google Cloud client

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. In **APIs & Services > Library**, enable Gmail API, Google Sheets API, Google Forms API, and Google Calendar API for the services you plan to demonstrate.
3. Open **Google Auth Platform > Branding** and configure the application name, support email, and developer contact.
4. Configure **Audience**. Use **Internal** only for an eligible Google Workspace organization. For **External** in **Testing**, add the exact Google account you will connect under **Test users**.
5. Add the intended scopes under **Data Access**. The first connection requests Gmail read. Authorize additional scopes from the Integrations page when required.

| Capability | Scope suffix (prefix `https://www.googleapis.com/auth/`) |
| --- | --- |
| Read scoped Gmail inbox and check account | `gmail.readonly` |
| Send notifications | `gmail.send` |
| Maintain the private tracker | `spreadsheets` |
| Create and publish forms | `forms.body` |
| Read registration responses | `forms.responses.readonly` |
| Read and write Calendar events | `calendar.events` |

6. In **Clients**, create an OAuth client of type **Web application**.
7. Add the exact authorized redirect URI `http://localhost:8000/api/auth/google/callback`. Open the app using `localhost` so the coordinator session is available on callback.
8. Keep the client ID and client secret available for the backend configuration.

Google's [server-side OAuth guide](https://developers.google.com/identity/protocols/oauth2/web-server) describes offline access and incremental authorization. Google documents a [seven-day refresh token lifetime for most External apps in Testing](https://developers.google.com/identity/protocols/oauth2). Reconnect when testing authorization expires. A public deployment may require OAuth verification, an approved privacy policy, and Google security review, particularly for restricted Gmail access.

## Configure the local environment

Run the installation commands in [README](README.md) first. If `.env` already contains generated keys, use that file. For a fresh checkout, run these commands in the project root:

```powershell
Copy-Item .env.example .env
& ./backend/.venv/Scripts/python.exe backend/generate_keys.py
```

Place the generated coordinator password, signing secret and encryption key in the local `.env` file. Keep the encryption key stable while using a database with OAuth credentials. Set:

- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` from the Web client.
- `GEMINI_API_KEY` and `GEMINI_MODEL` to a model available to your Gemini project that supports [structured output](https://ai.google.dev/gemini-api/docs/structured-output).
- `COORDINATOR_EMAIL` as the local application login. Use a private `COORDINATOR_PASSWORD`. Restart the backend after changing these values.
- `TRUSTED_SENDERS` to comma-separated test sender addresses. Keep the test email inside the configured recruitment keywords. Set `GMAIL_RECRUITMENT_LABEL` if you want an additional Gmail label filter.
- `GOOGLE_TEST_RECIPIENT` to the exact connected Gmail address for a consolidated demo message. For student outreach, leave that setting empty and set an explicit `RECIPIENT_ALLOWLIST` and `MAX_WORKFLOW_EMAILS`. The student record must also authorize outreach. Example-domain addresses are excluded.
- Set each authorized action to `true` independently with `AUTO_SHEETS`, `AUTO_FORMS`, `AUTO_CALENDAR`, `AUTO_NOTIFICATIONS`, and `AUTO_REMINDERS`. Live mode and Autopilot are selected in the app.

Restart the backend. Sign in locally, select **Connect Google Account**, choose the Google test user, and grant Gmail read access. Check the account shown in **Integrations**. Use the permission buttons for Sheets, Forms, Calendar, and Gmail sending, then test the enabled services. Sheets and Forms read-back tests require an existing CampusPilot-created resource. The Gemini test makes a live request when configured.

## TechNova live demo

1. Confirm Integration status, connection permissions, and the safe test destination.
2. Choose Live Mode, then enable Autopilot. This sets a Gmail cutoff from the time monitoring was enabled.
3. Run `& ./backend/.venv/Scripts/python.exe backend/demo_email.py` from the project root to generate a TechNova announcement with future Asia/Kolkata dates. Send it from the trusted test account to the connected inbox. Apply the configured label if using one.
4. Allow the 60-second Gmail poll to run. In the Command Center, inspect the actual Gmail message, Gemini extraction, deterministic eligibility, and audit trail. Review the plan if the sender, criteria, schedule, or registration link requires approval.
5. Open each actual link returned by Google and check that the tracker and Calendar match the email. For a CampusPilot-created Form, test the responder URL as an intended responder and record that access in Recruitment Drives. Then use the Notifications page to send the authorized test message. Gmail acceptance is recorded by message ID.
6. Submit a response as a synthetic student for the demo if access permits it. Registration synchronization validates identity and eligibility against SQLite. Invalid or mismatched submissions are marked for review.
7. Reply in the same Gmail thread with an updated CGPA requirement. Inspect the proposed change and newly eligible cohort. Approve to apply the change. Present the measured run duration and real API evidence from the execution report.

Google documents [publishing and responder access](https://developers.google.com/workspace/forms/api/guides/publish-form). If Workspace policy restricts sharing, adjust the form's responder permissions in Google or use a permitted account. Enable reminders only when response synchronization is available for the drive.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `redirect_uri_mismatch` | Web client redirect URI and `GOOGLE_REDIRECT_URI` must match exactly. |
| `access_denied` | Account, OAuth audience, consent and authorized test users. |
| `invalid_client` | Client ID and secret belong to the same Web OAuth client. |
| `insufficientPermissions` | Request the missing permission in Integrations and inspect granted scopes. |
| `invalid_grant` or expired refresh token | Start a fresh authorization flow. In Testing, reconnect after the refresh token expires. |
| API disabled | Enable the API in the project that owns the OAuth client, let changes propagate, and retry. |
| OAuth state expired | Restart the flow in the same signed-in browser window using the localhost app URL. |
| Gmail message absent | Check Live Mode, Autopilot cutoff, inbox placement, keyword terms, and required label. |
| Gemini fallback used | Check the key, chosen model, and API response. Review the fallback result before approving live actions. |
| Send outcome unconfirmed | Compare the notification log to Gmail Sent before taking corrective action. |

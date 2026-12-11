# CampusPilot AI

**An autonomous multi-application agent for campus recruitment workflow automation**  
*From Inbox to Opportunity Automatically*

Built for the Vlinder Beyond the Chat Box AI Agent Hackathon, Track 1 Autopilot.

CampusPilot reads recruitment messages from a scoped Gmail inbox, extracts requirements with Gemini, and evaluates eligibility with deterministic rules. A persistent workflow presents the action plan and records coordinator decisions, tool results, and measured duration. Depending on granted permissions and coordinator authorization, it can write a private Google Sheets tracker, publish a Google Form, create a Calendar event, and send Gmail notifications.

## Local start on Windows

Requires Python 3.11+, Node.js and npm. In PowerShell, run from this directory:

```powershell
python -m venv backend/.venv
& ./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
cmd /c start.bat
```

Open http://localhost:5173. Swagger is at http://localhost:8000/docs. Without a local environment file, the development sandbox coordinator is `coordinator@example.com` with password `CampusPilot2026!`. The services bind to localhost. Use a private password and independent keys before configuring OAuth.

To start each service in its own terminal:

```powershell
cd backend
& ./.venv/Scripts/python.exe -m uvicorn app.main:app --host localhost --port 8000 --no-access-log
```

```powershell
cd frontend
npm.cmd run dev -- --host localhost --strictPort
```

## Live mode

Follow [Google OAuth and the live demo](GOOGLE_SETUP.md) for the environment variables, API permissions, account consent, and TechNova test email. A Gmail account and Gemini API credentials are required for live verification. Each live write has its own opt-in environment flag. The Forms publishing response and intended responder access are checked separately. Confirm responder access from the drive before sending its registration URL.

The **Run Sandbox Demo** button processes a sample email and records results in SQLite. The sandbox has synthetic students, an Excel tracker, local registration, an ICS calendar artifact, and a local outbox. Use its Command Center to review persisted steps, decisions, and the execution report. The demo uses the same workflow engine as live Gmail monitoring.

## Project layout

```text
CampusPilot-AI/
  backend/
    app/
      agents/        Persistent workflow and action policy
      integrations/  Google OAuth and API adapters
      models/        SQLAlchemy models and Pydantic schemas
      routes/        Protected FastAPI endpoints
      services/      Extraction, eligibility, inbox, registration and updates
      utils/         Session and encryption utilities
    tests/
    demo_email.py
    generate_keys.py
    requirements.txt
  frontend/          React, TypeScript, Vite and Tailwind
  sample_data/       Synthetic student CSV and recruitment scenarios
  docs/
  GOOGLE_SETUP.md
  start.bat
```

## Verification

```powershell
cd backend
& ./.venv/Scripts/python.exe -m pytest -q --basetemp=.pytest_cache/test-run
```

```powershell
npm.cmd --prefix frontend run build
```

Unit and API tests use synthetic data and substitute Google calls where needed. Live verification requires separate Google consent and actual provider responses. Present the source Gmail message, eligibility explanations, measured elapsed time, and external resource IDs together in the Command Center. Time savings depend on the coordinator-entered manual baseline.

## Operational limits

Use a single backend worker per SQLite database. The workspace binds to one Gmail account. Exercise each live permission and responder-sharing policy before a real recruiting run. A dropped response to Gmail send or resource creation can require reconciliation in Google before any corrective action. Cancellation sends a workflow to review for manual resource reconciliation. Existing company forms are linked only after coordinator approval and their responses are outside CampusPilot's Forms synchronization. Calendar conflict checks inspect the primary calendar. Timed events currently use a three-hour allocation.

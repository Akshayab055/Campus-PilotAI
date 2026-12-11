# CampusPilot AI

### From Inbox to Opportunity Automatically

CampusPilot AI is an AI-based automation system that helps college placement coordinators manage campus recruitment activities.

This project was developed for the Vlinder "Beyond the Chat Box – AI Agent Hackathon" under Track 1 – Autopilot.

## Problem Statement

Placement coordinators spend a lot of time reading recruitment emails, checking student eligibility, creating registration forms, scheduling placement drives and sending notifications.

Managing these activities manually takes time and may lead to errors or missed opportunities.

## Proposed Solution

CampusPilot AI automates the campus recruitment process by reading recruitment emails, extracting important information, identifying eligible students and preparing recruitment activities with coordinator approval.

## Key Features

- Automatic recruitment email monitoring
- AI-based information extraction
- Student eligibility checking
- Google Forms integration
- Google Sheets integration
- Google Calendar scheduling
- Email notifications
- Student registration management
- Placement dashboard and analytics
- AI Agent Command Center
- Workflow tracking and audit logs
- Human approval before sensitive actions
- Sandbox mode for testing

## Technologies Used

### Frontend
- React.js
- TypeScript
- Tailwind CSS
- Vite

### Backend
- Python
- FastAPI
- SQLAlchemy
- Pydantic

### Database
- SQLite

### Artificial Intelligence
- Google Gemini API
- AI Agent Workflow Engine
- Rule-based eligibility checking

### Integrations
- Gmail API
- Google Sheets API
- Google Forms API
- Google Calendar API
- Google OAuth 2.0

## How It Works

1. The system reads recruitment emails from Gmail.
2. Gemini AI extracts company details, eligibility criteria and deadlines.
3. The system checks student records using eligibility rules.
4. Eligible students are identified automatically.
5. The AI agent prepares a recruitment action plan.
6. The placement coordinator reviews and approves the actions.
7. Based on permissions, the system creates registration forms, spreadsheets and calendar events.
8. Notifications are sent to eligible students when authorized.
9. All activities are recorded in the dashboard and audit logs.

## System Architecture

Recruitment Email
        |
        v
AI Information Extraction
        |
        v
Student Eligibility Checking
        |
        v
AI Agent Workflow Engine
        |
        v
Coordinator Approval
        |
        v
Google Forms, Sheets, Calendar and Gmail
        |
        v
Dashboard and Audit Logs

## Safety and Security

- Human approval before sensitive actions.
- Google OAuth for secure account access.
- API keys stored in local environment files.
- Permission-based access to Google services.
- Audit logs to track system activities.
- Sandbox mode to test workflows safely.
- Input validation and error handling.

## Project Structure

    CampusPilot-AI/
    ├── backend/
    │   ├── app/
    │   │   ├── agents/
    │   │   ├── integrations/
    │   │   ├── models/
    │   │   ├── routes/
    │   │   ├── services/
    │   │   └── utils/
    │   ├── tests/
    │   └── requirements.txt
    ├── frontend/
    ├── sample_data/
    ├── docs/
    ├── GOOGLE_SETUP.md
    ├── README.md
    └── start.bat

## Installation and Setup

### Requirements

- Python 3.11 or above
- Node.js
- npm

### Step 1: Clone the Repository

```bash
git clone https://github.com/Akshayab055/Campus-PilotAI.git
cd Campus-PilotAI
```

### Step 2: Install Backend Dependencies

```powershell
python -m venv backend/.venv
& ./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

### Step 3: Install Frontend Dependencies

```powershell
npm.cmd --prefix frontend ci
```

### Step 4: Run the Application

```powershell
cmd /c start.bat
```

### Step 5: Open the Application

Frontend: http://localhost:5173

Backend API: http://localhost:8000/docs

## Sandbox Mode

The sandbox mode allows users to test the application without connecting real Google accounts.

It uses sample recruitment emails and student data to demonstrate eligibility checking, registration, calendar scheduling and notification workflows.

Click the "Run Sandbox Demo" button to test the system.

## Live Mode

Live mode requires Google OAuth credentials, Gemini API credentials and the required Google API permissions.

Follow the instructions in [GOOGLE_SETUP.md](GOOGLE_SETUP.md) to configure live mode.

## Testing

Run backend tests from the project root:

```powershell
cd backend
& ./.venv/Scripts/python.exe -m pytest -q --basetemp=.pytest_cache/test-run
```

Run the frontend build check from the project root:

```powershell
npm.cmd --prefix frontend run build
```

Sandbox testing uses sample data. Live testing requires valid Google credentials and permissions.

## Benefits

- Reduces manual work for placement coordinators.
- Saves time in recruitment management.
- Helps reduce human errors.
- Identifies eligible students automatically.
- Organizes recruitment activities in one platform.
- Helps prevent missed placement opportunities.



## Developed By

Akshaya B

B.Tech – Artificial Intelligence and Data Science

National Engineering College

## Conclusion

CampusPilot AI simplifies campus recruitment by combining artificial intelligence, workflow automation and Google services. It helps placement coordinators manage recruitment activities efficiently while maintaining human control over important decisions.

"""Application configuration loaded from environment variables."""
from __future__ import annotations

import secrets
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(PROJECT_ROOT / ".env"), str(BASE_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CampusPilot AI"
    APP_ENV: str = "development"
    SESSION_SECRET: str = ""
    TOKEN_ENCRYPTION_KEY: str = ""
    COORDINATOR_EMAIL: str = "coordinator@example.com"
    COORDINATOR_PASSWORD: str = "CampusPilot2026!"
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'campuspilot.db').as_posix()}"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/google/callback"
    GMAIL_POLL_INTERVAL_SECONDS: int = 60
    REGISTRATION_SYNC_INTERVAL_SECONDS: int = 120
    APP_TIMEZONE: str = "Asia/Kolkata"
    GMAIL_RECRUITMENT_LABEL: str = ""
    GMAIL_RECRUITMENT_KEYWORDS: str = "campus recruitment,placement drive,hiring,job opportunity,recruitment drive,eligibility criteria,registration deadline,campus hiring,placement announcement"
    TRUSTED_SENDERS: str = ""
    RECIPIENT_ALLOWLIST: str = ""
    GOOGLE_TEST_RECIPIENT: str = ""
    MAX_WORKFLOW_EMAILS: int = 10
    AUTO_SHEETS: bool = False
    AUTO_FORMS: bool = False
    AUTO_CALENDAR: bool = False
    AUTO_NOTIFICATIONS: bool = False
    AUTO_REMINDERS: bool = False

    DEFAULT_EXECUTION_MODE: str = "sandbox"
    DEFAULT_AUTOPILOT_ENABLED: bool = False
    ENABLE_BACKGROUND_SCHEDULER: bool = True

    REQUIRE_APPROVAL_IN_LIVE_MODE: bool = True

    @property
    def sandbox_exports_dir(self) -> Path:
        path = BASE_DIR / "sandbox_exports"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip() and self.GEMINI_MODEL.strip())

    @property
    def google_oauth_configured(self) -> bool:
        return bool(
            self.GOOGLE_CLIENT_ID
            and self.GOOGLE_CLIENT_ID.strip()
            and self.GOOGLE_CLIENT_SECRET
            and self.GOOGLE_CLIENT_SECRET.strip()
        )


settings = Settings()
if not settings.COORDINATOR_PASSWORD and not (settings.GOOGLE_CLIENT_ID or settings.GOOGLE_CLIENT_SECRET or settings.APP_ENV == "production"):
    settings.COORDINATOR_PASSWORD = "CampusPilot2026!"
if (settings.GOOGLE_CLIENT_ID or settings.GOOGLE_CLIENT_SECRET or settings.APP_ENV == "production"):
    from cryptography.fernet import Fernet

    if (len(settings.SESSION_SECRET) < 32 or not settings.TOKEN_ENCRYPTION_KEY
            or settings.COORDINATOR_PASSWORD == "CampusPilot2026!"
            or len(settings.COORDINATOR_PASSWORD) < 12):
        raise ValueError("Configure SESSION_SECRET, TOKEN_ENCRYPTION_KEY and a private coordinator password before enabling Google OAuth.")
    Fernet(settings.TOKEN_ENCRYPTION_KEY.encode())
if not settings.SESSION_SECRET:
    settings.SESSION_SECRET = secrets.token_urlsafe(48)

"""Security, hashing, token signing, masking, and sanitization utilities."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from typing import Any, Optional

from app.config import settings


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
    return f"pbkdf2_sha256${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def create_access_token(payload: dict[str, Any], ttl_seconds: int = 86400) -> str:
    data = dict(payload)
    data["exp"] = int(time.time()) + ttl_seconds
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(settings.SESSION_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(settings.SESSION_SECRET.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def compute_content_hash(sender: str, subject: str, body: str) -> str:
    normalized = f"{sender.strip().lower()}|{subject.strip().lower()}|{re.sub(r'\\s+', ' ', body.strip())}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def mask_secret(value: Optional[str], visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible * 2:
        return "*" * len(value)
    return f"{value[:visible]}...{value[-visible:]}"


def sanitize_untrusted_email_text(text: str) -> str:
    """Neutralize prompt-injection control markers in untrusted email bodies."""
    if not text:
        return ""
    # Remove null bytes and excessive control characters while preserving normal newlines/tabs
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Neutralize explicit XML/system role delimiters if someone tries prompt injection
    cleaned = re.sub(r"(?i)</?(system|assistant|developer|tool_call|instructions?)>", "[filtered-tag]", cleaned)
    return cleaned.strip()


def encrypt_token_blob(data: dict[str, Any]) -> str:
    from cryptography.fernet import Fernet
    return Fernet(settings.TOKEN_ENCRYPTION_KEY.encode()).encrypt(json.dumps(data).encode()).decode()


def decrypt_token_blob(blob: Optional[str]) -> Optional[dict[str, Any]]:
    from cryptography.fernet import Fernet, InvalidToken
    if not blob:
        return None
    try:
        return json.loads(Fernet(settings.TOKEN_ENCRYPTION_KEY.encode()).decrypt(blob.encode()))
    except (InvalidToken, ValueError):
        return None

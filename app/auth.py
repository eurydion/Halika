from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets

from app.config import get_settings


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return hmac.compare_digest(digest, expected)


def _sign(data: bytes) -> str:
    secret = get_settings().secret_key.strip()
    if not secret:
        raise ValueError("SECRET_KEY is required for session signing.")
    return hmac.new(secret.encode("utf-8"), data, hashlib.sha256).hexdigest()


def create_session_token(email: str, hours: int = 12) -> str:
    payload = {
        "email": email,
        "exp": (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat(),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("utf-8")
    sig = _sign(raw)
    return f"{encoded}.{sig}"


def verify_session_token(token: str) -> str | None:
    try:
        encoded, sig = token.split(".", 1)
        raw = base64.urlsafe_b64decode(encoded.encode("utf-8"))
    except Exception:
        return None

    expected_sig = _sign(raw)
    if not hmac.compare_digest(sig, expected_sig):
        return None

    try:
        payload = json.loads(raw.decode("utf-8"))
        email = str(payload["email"]).strip().lower()
        exp = datetime.fromisoformat(str(payload["exp"]))
    except Exception:
        return None

    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        return None

    return email

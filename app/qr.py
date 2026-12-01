from __future__ import annotations

import hmac
import hashlib
from pathlib import Path

import qrcode

from app.config import get_settings


BASE_DIR = Path(__file__).resolve().parent.parent
QR_DIR = BASE_DIR / "qrcodes"


def sign(attendee_id: str) -> str:
    secret_key = get_settings().secret_key.strip()
    if not secret_key:
        raise ValueError("SECRET_KEY is required for QR signing.")
    digest = hmac.new(
        secret_key.encode("utf-8"), attendee_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return digest[:16]


def make_payload(attendee_id: str) -> str:
    return f"HALIKA:{attendee_id}.{sign(attendee_id)}"


def parse_payload(text: str) -> str | None:
    raw = text.strip()
    if not raw.startswith("HALIKA:"):
        return None

    body = raw[len("HALIKA:") :]
    if "." not in body:
        return None

    attendee_id, provided_sig = body.split(".", 1)
    if len(attendee_id) != 32 or not all(c in "0123456789abcdef" for c in attendee_id):
        return None

    if len(provided_sig) != 16 or not all(c in "0123456789abcdef" for c in provided_sig):
        return None

    expected_sig = sign(attendee_id)
    if not hmac.compare_digest(expected_sig, provided_sig):
        return None

    return attendee_id


def generate_png(attendee_id: str) -> str:
    payload = make_payload(attendee_id)
    QR_DIR.mkdir(parents=True, exist_ok=True)
    file_path = QR_DIR / f"{attendee_id}.png"

    img = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    img.add_data(payload)
    img.make(fit=True)

    image = img.make_image(fill_color="black", back_color="white")
    image.save(file_path)
    return str(file_path.relative_to(BASE_DIR)).replace("\\", "/")

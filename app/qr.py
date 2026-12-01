from __future__ import annotations

import hmac
import hashlib
from pathlib import Path

import qrcode

from app.config import get_settings


BASE_DIR = Path(__file__).resolve().parent.parent
QR_DIR = BASE_DIR / "qrcodes"


def sign(event_id: str, attendee_id: str) -> str:
    secret_key = get_settings().secret_key.strip()
    if not secret_key:
        raise ValueError("SECRET_KEY is required for QR signing.")
    message = f"{event_id}:{attendee_id}"
    digest = hmac.new(
        secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return digest[:16]


def make_payload(event_id: str, attendee_id: str) -> str:
    return f"HALIKA:{event_id}:{attendee_id}.{sign(event_id, attendee_id)}"


def parse_payload(text: str) -> tuple[str, str] | None:
    raw = text.strip()
    if not raw.startswith("HALIKA:"):
        return None

    body = raw[len("HALIKA:") :]
    if "." not in body:
        return None

    ids_part, provided_sig = body.split(".", 1)
    if ":" not in ids_part:
        return None
    event_id, attendee_id = ids_part.split(":", 1)

    if len(event_id) != 32 or not all(c in "0123456789abcdef" for c in event_id):
        return None

    if len(attendee_id) != 32 or not all(c in "0123456789abcdef" for c in attendee_id):
        return None

    if len(provided_sig) != 16 or not all(c in "0123456789abcdef" for c in provided_sig):
        return None

    expected_sig = sign(event_id, attendee_id)
    if not hmac.compare_digest(expected_sig, provided_sig):
        return None

    return event_id, attendee_id


def generate_png(event_id: str, attendee_id: str) -> str:
    payload = make_payload(event_id, attendee_id)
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

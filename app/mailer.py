from __future__ import annotations

import html
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
import smtplib

from app.config import get_settings


BASE_DIR = Path(__file__).resolve().parent.parent
OUTBOX_DIR = BASE_DIR / "outbox"
TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "email.html"


def _render_email_html(attendee: dict[str, str]) -> str:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return (
        template.replace("{{FULL_NAME}}", html.escape(attendee["full_name"]))
        .replace("{{EVENT_NAME}}", html.escape(attendee["event_name"]))
        .replace("{{EVENT_DATE}}", html.escape(attendee["event_date"]))
        .replace("{{EVENT_VENUE}}", html.escape(attendee["event_venue"]))
        .replace("{{REGISTRATION_ID}}", html.escape(attendee["id"]))
        .replace("{{TICKET_URL}}", html.escape(attendee.get("ticket_url") or get_settings().base_url))
    )


def _render_email_text(attendee: dict[str, str]) -> str:
    return (
        f"Halika\n\n"
        f"You're registered, {attendee['full_name']}.\n\n"
        f"{attendee['event_name']}\n{attendee['event_date']}\n{attendee['event_venue']}\n\n"
        "Show this QR code at the entrance.\n"
        f"View your ticket online: {attendee.get('ticket_url', '')}\n"
        f"Ticket ID: {attendee['id'][:8].upper()}\n"
    )


def _build_message(attendee: dict[str, str]) -> tuple[EmailMessage, str]:
    settings = get_settings()
    subject = f"Your ticket for {attendee['event_name']}"
    sender = f"{settings.email_from_name} <{settings.email_from}>" if settings.email_from else settings.email_from_name
    recipient = attendee["email"]

    qr_file = BASE_DIR / attendee["qr_path"]
    if not qr_file.exists():
        raise FileNotFoundError(f"QR file not found: {qr_file}")
    qr_bytes = qr_file.read_bytes()

    html_body = _render_email_html(attendee)
    text_body = _render_email_text(attendee)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient

    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    html_part = msg.get_payload()[1]
    html_part.add_related(
        qr_bytes,
        maintype="image",
        subtype="png",
        cid="<qr>",
        disposition="inline",
        filename="halika-ticket.png",
    )

    msg.add_attachment(
        qr_bytes,
        maintype="image",
        subtype="png",
        filename="halika-ticket.png",
    )

    return msg, html_body


def _send_console(msg: EmailMessage, html_body: str, attendee_id: str) -> str:
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S-%f")
    base = f"{stamp}-{attendee_id}"
    eml_path = OUTBOX_DIR / f"{base}.eml"
    html_path = OUTBOX_DIR / f"{base}.html"

    eml_path.write_bytes(msg.as_bytes())
    html_path.write_text(html_body, encoding="utf-8")
    return str(eml_path)


def _send_smtp(msg: EmailMessage) -> None:
    settings = get_settings()
    if not settings.smtp_user or not settings.smtp_password:
        raise ValueError("SMTP_USER and SMTP_PASSWORD are required for smtp mode.")

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(msg)


def send_ticket(attendee: dict[str, str]) -> str:
    settings = get_settings()
    mode = settings.email_mode

    msg, html_body = _build_message(attendee)

    if mode == "console":
        return _send_console(msg, html_body, attendee["id"])
    if mode == "smtp":
        _send_smtp(msg)
        return "smtp-sent"

    raise ValueError(f"Unsupported EMAIL_MODE: {mode}")

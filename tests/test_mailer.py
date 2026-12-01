from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.config import get_settings
from app.mailer import send_ticket


def _make_png(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (40, 40), color=(0, 0, 0))
    img.save(path)


def test_console_mode_writes_cid_email(monkeypatch):
    attendee_id = "f" * 32
    qr_rel = f"qrcodes/{attendee_id}.png"
    qr_abs = Path(qr_rel)
    _make_png(qr_abs)

    monkeypatch.setenv("EMAIL_MODE", "console")
    monkeypatch.setenv("EMAIL_FROM", "noreply@example.com")
    monkeypatch.setenv("EMAIL_FROM_NAME", "Halika")
    monkeypatch.setenv("EVENT_NAME", "Halika Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Hall A")
    get_settings.cache_clear()

    attendee = {
        "id": attendee_id,
        "full_name": "Test Person",
        "email": "person@example.com",
        "organization": "Halika Org",
        "contact_number": "+63 900 000 0000",
        "qr_path": qr_rel,
        "event_name": "Halika Event",
        "event_date": "2099-01-01",
        "event_venue": "Hall A",
    }

    eml_path = Path(send_ticket(attendee))
    assert eml_path.exists()

    content = eml_path.read_text(encoding="utf-8", errors="ignore")
    assert "Content-ID: <qr>" in content
    assert "Content-Disposition: inline" in content


def test_html_escapes_name(monkeypatch):
    attendee_id = "e" * 32
    qr_rel = f"qrcodes/{attendee_id}.png"
    qr_abs = Path(qr_rel)
    _make_png(qr_abs)

    monkeypatch.setenv("EMAIL_MODE", "console")
    monkeypatch.setenv("EMAIL_FROM", "noreply@example.com")
    monkeypatch.setenv("EMAIL_FROM_NAME", "Halika")
    monkeypatch.setenv("EVENT_NAME", "Halika Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Hall A")
    get_settings.cache_clear()

    attendee = {
        "id": attendee_id,
        "full_name": "<b>x</b>",
        "email": "person2@example.com",
        "organization": "Halika Org",
        "contact_number": "+63 900 000 0001",
        "qr_path": qr_rel,
        "event_name": "Halika Event",
        "event_date": "2099-01-01",
        "event_venue": "Hall A",
    }

    eml_path = Path(send_ticket(attendee))
    html_path = eml_path.with_suffix(".html")
    html_text = html_path.read_text(encoding="utf-8")
    assert "&lt;b&gt;x&lt;/b&gt;" in html_text
    assert "<b>x</b>" not in html_text

from __future__ import annotations

import sqlite3
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
import re
import time
import hmac

from pydantic import ValidationError

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import get_connection
from app.db import init_db
from app.mailer import send_ticket
from app.models import RegistrationIn
from app.qr import generate_png, parse_payload
from app.rate_limit import RateLimiter


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


app = FastAPI(title="Halika")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

rate_limiter = RateLimiter()
HEX32_RE = re.compile(r"^[0-9a-f]{32}$")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


def render_static(filename: str) -> str:
    settings = get_settings()
    content = (STATIC_DIR / filename).read_text(encoding="utf-8")
    return (
        content.replace("{{EVENT_NAME}}", settings.event_name)
        .replace("{{EVENT_DATE}}", settings.event_date)
        .replace("{{EVENT_VENUE}}", settings.event_venue)
    )


@app.get("/")
def index() -> HTMLResponse:
    return HTMLResponse(render_static("index.html"))


@app.get("/success")
def success() -> HTMLResponse:
    return HTMLResponse(render_static("success.html"))


@app.get("/checkin")
def checkin_page() -> HTMLResponse:
    return HTMLResponse(render_static("checkin.html"))


@app.get("/qr/{attendee_id}.png")
def get_qr(attendee_id: str):
    if not HEX32_RE.fullmatch(attendee_id):
        return JSONResponse(status_code=404, content={"message": "QR not found."})

    qr_file = BASE_DIR / "qrcodes" / f"{attendee_id}.png"
    if not qr_file.exists():
        return JSONResponse(status_code=404, content={"message": "QR not found."})

    return FileResponse(qr_file)


def _update_email_status(attendee_id: str, status: str, error: str | None = None) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE attendees SET email_status = ?, email_error = ? WHERE id = ?",
            (status, error, attendee_id),
        )
        conn.commit()
    finally:
        conn.close()


def _get_attendee(attendee_id: str) -> dict[str, str] | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, full_name, email, organization, contact_number, qr_path
            FROM attendees WHERE id = ?
            """,
            (attendee_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "organization": row["organization"],
        "contact_number": row["contact_number"],
        "qr_path": row["qr_path"],
    }


def _send_ticket_background(attendee_id: str) -> None:
    attendee = _get_attendee(attendee_id)
    if not attendee:
        return

    try:
        send_ticket(attendee)
        _update_email_status(attendee_id, "sent", None)
        return
    except Exception as first_error:
        time.sleep(5)
        try:
            send_ticket(attendee)
            _update_email_status(attendee_id, "sent", None)
            return
        except Exception as second_error:
            _update_email_status(attendee_id, "failed", str(second_error or first_error))


@app.post("/api/register")
async def register(request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"register:{client_ip}", limit=20, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many requests. Please try again in a minute."},
        )

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    try:
        data = RegistrationIn.model_validate(payload)
    except ValidationError as exc:
        errors: dict[str, str] = {}
        for issue in exc.errors():
            loc = issue.get("loc", [])
            if not loc:
                continue
            field = str(loc[-1])
            if field not in errors:
                errors[field] = issue.get("msg", "Invalid value")
        return JSONResponse(status_code=422, content={"errors": errors})

    attendee_id = uuid4().hex
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_connection()
    qr_path: str | None = None
    try:
        conn.execute(
            """
            INSERT INTO attendees (
                id, full_name, email, organization, contact_number,
                qr_path, email_status, email_error, created_at, checked_in_at, checked_in_by
            )
            VALUES (?, ?, ?, ?, ?, NULL, 'pending', NULL, ?, NULL, NULL)
            """,
            (
                attendee_id,
                data.full_name,
                data.email,
                data.organization,
                data.contact_number,
                created_at,
            ),
        )

        qr_path = generate_png(attendee_id)
        conn.execute(
            "UPDATE attendees SET qr_path = ? WHERE id = ?",
            (qr_path, attendee_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return JSONResponse(
            status_code=409,
            content={"message": "This email is already registered.", "field": "email"},
        )
    except Exception:
        conn.rollback()
        if qr_path:
            qr_file = BASE_DIR / qr_path
            if qr_file.exists():
                qr_file.unlink(missing_ok=True)
        return JSONResponse(
            status_code=500,
            content={"message": "Failed to create registration ticket. Please try again."},
        )
    finally:
        conn.close()

    # Step 3 hook:
    # - Send confirmation email in background

    background_tasks.add_task(_send_ticket_background, attendee_id)
    return JSONResponse(content={"id": attendee_id, "message": "Registration successful."})


@app.post("/api/checkin")
async def checkin(request: Request) -> JSONResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"checkin:{client_ip}", limit=60, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many requests. Please try again in a minute."},
        )

    provided_pin = request.headers.get("X-Halika-Pin", "")
    expected_pin = get_settings().checkin_pin
    if not expected_pin or not hmac.compare_digest(provided_pin, expected_pin):
        if not rate_limiter.allow(f"checkin-pin:{client_ip}", limit=10, window_seconds=60):
            return JSONResponse(
                status_code=429,
                content={"message": "Too many wrong PIN attempts. Please wait a minute."},
            )
        return JSONResponse(status_code=401, content={"message": "Invalid PIN."})

    try:
        data = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    payload = str(data.get("payload", ""))
    device = str(data.get("device", "")).strip() or None

    attendee_id = parse_payload(payload)
    if not attendee_id:
        return JSONResponse(content={"status": "invalid"})

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, full_name, organization, checked_in_at FROM attendees WHERE id = ?",
            (attendee_id,),
        ).fetchone()
        if not row:
            return JSONResponse(content={"status": "invalid"})

        now = datetime.now(timezone.utc).isoformat()
        update = conn.execute(
            """
            UPDATE attendees
            SET checked_in_at = ?, checked_in_by = ?
            WHERE id = ? AND checked_in_at IS NULL
            """,
            (now, device, attendee_id),
        )
        conn.commit()

        if update.rowcount == 1:
            return JSONResponse(
                content={
                    "status": "ok",
                    "name": row["full_name"],
                    "organization": row["organization"],
                    "checked_in_at": now,
                }
            )

        existing = conn.execute(
            "SELECT full_name, organization, checked_in_at FROM attendees WHERE id = ?",
            (attendee_id,),
        ).fetchone()
        return JSONResponse(
            content={
                "status": "already",
                "name": existing["full_name"],
                "organization": existing["organization"],
                "checked_in_at": existing["checked_in_at"],
            }
        )
    finally:
        conn.close()

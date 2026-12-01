from __future__ import annotations

import hmac
import html
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.auth import create_session_token, hash_password, verify_password, verify_session_token
from app.config import get_settings
from app.db import get_connection, init_db
from app.mailer import send_ticket
from app.models import RegistrationIn
from app.qr import generate_png, parse_payload
from app.rate_limit import RateLimiter


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

COOKIE_NAME = "halika_admin"
HEX32_RE = re.compile(r"^[0-9a-f]{32}$")
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])$")


app = FastAPI(title="Halika")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
rate_limiter = RateLimiter()


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    _bootstrap_admin()


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


def render_template(filename: str, context: dict[str, str]) -> str:
    content = (STATIC_DIR / filename).read_text(encoding="utf-8")
    for key, value in context.items():
        content = content.replace(f"{{{{{key}}}}}", html.escape(str(value)))
    return content


def _event_context(event: sqlite3.Row) -> dict[str, str]:
    return {
        "EVENT_NAME": event["name"],
        "EVENT_DATE": event["event_date"],
        "EVENT_VENUE": event["venue"],
        "EVENT_SLUG": event["slug"],
        "REGISTER_ENDPOINT": f"/api/e/{event['slug']}/register",
        "SUCCESS_URL": f"/e/{event['slug']}/success",
        "CHECKIN_API_ENDPOINT": f"/api/e/{event['slug']}/checkin",
    }


def _get_event_by_slug(slug: str) -> sqlite3.Row | None:
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT id, slug, name, event_date, venue, checkin_pin, is_published
            FROM events
            WHERE slug = ?
            """,
            (slug,),
        ).fetchone()
    finally:
        conn.close()


def _get_default_event() -> sqlite3.Row | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, slug, name, event_date, venue, checkin_pin, is_published
            FROM events
            WHERE is_published = 1
            ORDER BY created_at ASC
            LIMIT 1
            """
        ).fetchone()
        if row:
            return row
        return conn.execute(
            """
            SELECT id, slug, name, event_date, venue, checkin_pin, is_published
            FROM events
            ORDER BY created_at ASC
            LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()


def _bootstrap_admin() -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return

    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM organizers WHERE email = ?", (settings.admin_email,)
        ).fetchone()
        if existing:
            return

        conn.execute(
            """
            INSERT INTO organizers (id, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                uuid4().hex,
                settings.admin_email,
                hash_password(settings.admin_password),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _get_authenticated_admin_email(request: Request) -> str | None:
    token = request.cookies.get(COOKIE_NAME, "")
    if not token:
        return None

    email = verify_session_token(token)
    if not email:
        return None

    conn = get_connection()
    try:
        row = conn.execute("SELECT email FROM organizers WHERE email = ?", (email,)).fetchone()
        return row["email"] if row else None
    finally:
        conn.close()


def _require_admin_json(request: Request) -> str | JSONResponse:
    email = _get_authenticated_admin_email(request)
    if not email:
        return JSONResponse(status_code=401, content={"message": "Unauthorized."})
    return email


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
            SELECT
              a.id,
              a.full_name,
              a.email,
              a.organization,
              a.contact_number,
              a.qr_path,
              e.name AS event_name,
              e.event_date,
              e.venue
            FROM attendees a
            JOIN events e ON e.id = a.event_id
            WHERE a.id = ?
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
        "event_name": row["event_name"],
        "event_date": row["event_date"],
        "event_venue": row["venue"],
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


@app.get("/")
def root():
    event = _get_default_event()
    if not event:
        return HTMLResponse("<h1>Halika</h1><p>No events yet.</p>", status_code=200)
    return RedirectResponse(url=f"/e/{event['slug']}", status_code=307)


@app.get("/e/{slug}")
def event_register_page(slug: str):
    event = _get_event_by_slug(slug)
    if not event or not event["is_published"]:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return HTMLResponse(render_template("index.html", _event_context(event)))


@app.get("/e/{slug}/success")
def event_success_page(slug: str):
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return HTMLResponse(render_template("success.html", _event_context(event)))


@app.get("/e/{slug}/checkin")
def event_checkin_page(slug: str):
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return HTMLResponse(render_template("checkin.html", _event_context(event)))


@app.get("/success")
def legacy_success() -> RedirectResponse:
    event = _get_default_event()
    if not event:
        return RedirectResponse(url="/", status_code=307)
    return RedirectResponse(url=f"/e/{event['slug']}/success", status_code=307)


@app.get("/checkin")
def legacy_checkin() -> RedirectResponse:
    event = _get_default_event()
    if not event:
        return RedirectResponse(url="/", status_code=307)
    return RedirectResponse(url=f"/e/{event['slug']}/checkin", status_code=307)


@app.get("/qr/{attendee_id}.png")
def get_qr(attendee_id: str):
    if not HEX32_RE.fullmatch(attendee_id):
        return JSONResponse(status_code=404, content={"message": "QR not found."})

    qr_file = BASE_DIR / "qrcodes" / f"{attendee_id}.png"
    if not qr_file.exists():
        return JSONResponse(status_code=404, content={"message": "QR not found."})
    return FileResponse(qr_file)


async def _register_for_event(
    event: sqlite3.Row, request: Request, background_tasks: BackgroundTasks
) -> JSONResponse:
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
                id, event_id, full_name, email, organization, contact_number,
                qr_path, email_status, email_error, created_at, checked_in_at, checked_in_by
            )
            VALUES (?, ?, ?, ?, ?, ?, NULL, 'pending', NULL, ?, NULL, NULL)
            """,
            (
                attendee_id,
                event["id"],
                data.full_name,
                data.email,
                data.organization,
                data.contact_number,
                created_at,
            ),
        )

        qr_path = generate_png(event["id"], attendee_id)
        conn.execute(
            "UPDATE attendees SET qr_path = ? WHERE id = ?",
            (qr_path, attendee_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return JSONResponse(
            status_code=409,
            content={"message": "This email is already registered for this event.", "field": "email"},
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

    background_tasks.add_task(_send_ticket_background, attendee_id)
    return JSONResponse(content={"id": attendee_id, "message": "Registration successful."})


@app.post("/api/e/{slug}/register")
async def register_for_event(
    slug: str, request: Request, background_tasks: BackgroundTasks
) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event or not event["is_published"]:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return await _register_for_event(event, request, background_tasks)


@app.post("/api/register")
async def legacy_register(request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    event = _get_default_event()
    if not event:
        return JSONResponse(status_code=404, content={"message": "No event available."})
    return await _register_for_event(event, request, background_tasks)


async def _checkin_for_event(event: sqlite3.Row, request: Request) -> JSONResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"checkin:{client_ip}", limit=60, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many requests. Please try again in a minute."},
        )

    provided_pin = request.headers.get("X-Halika-Pin", "")
    expected_pin = event["checkin_pin"]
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

    parsed = parse_payload(payload)
    if not parsed:
        return JSONResponse(content={"status": "invalid"})

    payload_event_id, attendee_id = parsed
    if payload_event_id != event["id"]:
        return JSONResponse(content={"status": "invalid"})

    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, full_name, organization, checked_in_at
            FROM attendees
            WHERE id = ? AND event_id = ?
            """,
            (attendee_id, event["id"]),
        ).fetchone()
        if not row:
            return JSONResponse(content={"status": "invalid"})

        now = datetime.now(timezone.utc).isoformat()
        update = conn.execute(
            """
            UPDATE attendees
            SET checked_in_at = ?, checked_in_by = ?
            WHERE id = ? AND event_id = ? AND checked_in_at IS NULL
            """,
            (now, device, attendee_id, event["id"]),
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
            """
            SELECT full_name, organization, checked_in_at
            FROM attendees
            WHERE id = ? AND event_id = ?
            """,
            (attendee_id, event["id"]),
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


@app.post("/api/e/{slug}/checkin")
async def checkin_for_event(slug: str, request: Request) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return await _checkin_for_event(event, request)


@app.post("/api/checkin")
async def legacy_checkin_api(request: Request) -> JSONResponse:
    event = _get_default_event()
    if not event:
        return JSONResponse(status_code=404, content={"message": "No event available."})
    return await _checkin_for_event(event, request)


@app.get("/admin/login")
def admin_login_page() -> HTMLResponse:
    return HTMLResponse(render_template("admin-login.html", {}))


@app.post("/api/admin/login")
async def admin_login(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if not email or not password:
        return JSONResponse(status_code=422, content={"message": "Email and password are required."})

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT email, password_hash FROM organizers WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()

    if not row or not verify_password(password, row["password_hash"]):
        return JSONResponse(status_code=401, content={"message": "Invalid credentials."})

    token = create_session_token(email)
    response = JSONResponse(content={"message": "ok"})
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=12 * 60 * 60,
    )
    return response


@app.post("/api/admin/logout")
def admin_logout() -> JSONResponse:
    response = JSONResponse(content={"message": "ok"})
    response.delete_cookie(COOKIE_NAME)
    return response


@app.get("/admin/events")
def admin_events_page(request: Request):
    if not _get_authenticated_admin_email(request):
        return RedirectResponse(url="/admin/login", status_code=307)
    return HTMLResponse(render_template("admin-events.html", {}))


@app.get("/admin/e/{slug}/attendees")
def admin_event_attendees_page(slug: str, request: Request):
    if not _get_authenticated_admin_email(request):
        return RedirectResponse(url="/admin/login", status_code=307)
    return HTMLResponse(render_template("admin-attendees.html", {"EVENT_SLUG": slug}))


@app.get("/api/admin/events")
def admin_list_events(request: Request):
    auth = _require_admin_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
              e.id,
              e.slug,
              e.name,
              e.event_date,
              e.venue,
              e.is_published,
              e.created_at,
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            GROUP BY e.id, e.slug, e.name, e.event_date, e.venue, e.is_published, e.created_at
            ORDER BY e.created_at DESC
            """
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(
        content={
            "events": [
                {
                    "id": row["id"],
                    "slug": row["slug"],
                    "name": row["name"],
                    "event_date": row["event_date"],
                    "venue": row["venue"],
                    "is_published": bool(row["is_published"]),
                    "created_at": row["created_at"],
                    "attendee_count": int(row["attendee_count"] or 0),
                    "checked_in_count": int(row["checked_in_count"] or 0),
                }
                for row in rows
            ]
        }
    )


@app.post("/api/admin/events")
async def admin_create_event(request: Request):
    auth = _require_admin_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    slug = str(body.get("slug", "")).strip().lower()
    name = str(body.get("name", "")).strip()
    event_date = str(body.get("event_date", "")).strip()
    venue = str(body.get("venue", "")).strip()
    checkin_pin = str(body.get("checkin_pin", "")).strip()
    is_published = bool(body.get("is_published", True))

    if not SLUG_RE.fullmatch(slug):
        return JSONResponse(
            status_code=422,
            content={"message": "Slug must be 3-63 chars, lowercase letters, numbers, and hyphens."},
        )
    if not name or not event_date or not venue:
        return JSONResponse(status_code=422, content={"message": "Name, date, and venue are required."})
    if len(checkin_pin) < 6:
        return JSONResponse(status_code=422, content={"message": "Check-in PIN must be at least 6 characters."})

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO events (id, slug, name, event_date, venue, checkin_pin, is_published, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uuid4().hex,
                slug,
                name,
                event_date,
                venue,
                checkin_pin,
                1 if is_published else 0,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return JSONResponse(status_code=409, content={"message": "Event slug already exists."})
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event created.", "slug": slug})


@app.get("/api/admin/events/{slug}/attendees")
def admin_event_attendees(slug: str, request: Request):
    auth = _require_admin_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, full_name, email, organization, contact_number, created_at, checked_in_at, email_status
            FROM attendees
            WHERE event_id = ?
            ORDER BY created_at DESC
            """,
            (event["id"],),
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(
        content={
            "event": {
                "slug": event["slug"],
                "name": event["name"],
                "event_date": event["event_date"],
                "venue": event["venue"],
            },
            "attendees": [
                {
                    "id": row["id"],
                    "full_name": row["full_name"],
                    "email": row["email"],
                    "organization": row["organization"],
                    "contact_number": row["contact_number"],
                    "created_at": row["created_at"],
                    "checked_in_at": row["checked_in_at"],
                    "email_status": row["email_status"],
                }
                for row in rows
            ],
        }
    )

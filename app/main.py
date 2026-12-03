from __future__ import annotations

import csv
import hashlib
import hmac
import html
import io
import random
import re
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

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
ALLOWED_TABS = {"upcoming", "past", "drafts", "mine"}
COVER_TONES = 6

EVENT_COLUMNS = """
  e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
  e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
  e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at, e.cover_tone
"""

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def render_template(filename: str, context: dict[str, str]) -> str:
    content = (STATIC_DIR / filename).read_text(encoding="utf-8")
    for key, value in context.items():
        content = content.replace(f"{{{{{key}}}}}", html.escape(str(value)))
    return content


def _not_found_page(path: str = "") -> HTMLResponse:
    return HTMLResponse(
        render_template("404.html", {"REQUEST_PATH": path or "unknown"}),
        status_code=404,
    )


def _safe_next(next_url: str | None) -> str:
    if not next_url:
        return "/events"
    next_url = next_url.strip()
    if not next_url.startswith("/") or next_url.startswith("//"):
        return "/events"
    return next_url


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if len(slug) < 3:
        slug = f"event-{uuid4().hex[:6]}"
    if len(slug) > 63:
        slug = slug[:63].strip("-")
    if len(slug) < 3:
        slug = f"event-{uuid4().hex[:6]}"
    return slug


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today_key() -> str:
    """Local date prefix used to split upcoming/past (events today stay upcoming)."""
    return date.today().isoformat()


def _parse_when(value: object) -> tuple[datetime | None, bool]:
    raw = str(value or "").strip()
    if not raw:
        return None, False
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None, False
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed, ("T" in raw or " " in raw)


def _time_label(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def _when(value: object) -> dict[str, object]:
    raw = str(value or "").strip()
    dt, has_time = _parse_when(raw)
    if not dt:
        label = raw or "Date to be announced"
        return {
            "date_label": label,
            "time_label": "",
            "short_label": label,
            "month": "",
            "day": "",
            "weekday": "",
            "is_past": False,
        }

    year_suffix = f", {dt.year}" if dt.year != date.today().year else ""
    date_label = f"{dt:%A}, {dt:%B} {dt.day}{year_suffix}"
    time_label = _time_label(dt) if has_time else ""
    short = f"{dt:%a}, {dt:%b} {dt.day}{year_suffix}"
    if time_label:
        short += f" · {time_label}"
    return {
        "date_label": date_label,
        "time_label": time_label,
        "short_label": short,
        "month": dt.strftime("%b").upper(),
        "day": str(dt.day),
        "weekday": dt.strftime("%A"),
        "is_past": dt.date() < date.today(),
    }


def _format_timestamp(value: str | None) -> str:
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return value
    if dt.tzinfo is not None:
        dt = dt.astimezone()
    return f"{dt:%b} {dt.day}, {_time_label(dt)}"


def _default_tone(slug: str) -> int:
    return int(hashlib.sha1(slug.encode("utf-8")).hexdigest(), 16) % COVER_TONES


def _cover_tone(row: sqlite3.Row) -> int:
    tone = row["cover_tone"] if "cover_tone" in row.keys() else None
    if isinstance(tone, int) and 0 <= tone < COVER_TONES:
        return tone
    return _default_tone(row["slug"])


def _parse_tone(raw: object) -> int | None:
    if raw in (None, ""):
        return None
    try:
        tone = int(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return tone if 0 <= tone < COVER_TONES else None


def _event_status(row: sqlite3.Row) -> str:
    return row["status"] or ("published" if row["is_published"] else "draft")


def _public_url(path: str) -> str:
    return get_settings().base_url.rstrip("/") + path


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
            (uuid4().hex, settings.admin_email, hash_password(settings.admin_password), _now_iso()),
        )
        conn.commit()
    finally:
        conn.close()


def _get_authenticated_email(request: Request) -> str | None:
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


def _require_auth_json(request: Request) -> str | JSONResponse:
    email = _get_authenticated_email(request)
    if not email:
        return JSONResponse(status_code=401, content={"message": "Please sign in again."})
    return email


def _redirect_to_login(path: str) -> RedirectResponse:
    return RedirectResponse(url=f"/login?next={quote(_safe_next(path), safe='')}", status_code=307)


def _require_auth_page(request: Request) -> str | RedirectResponse:
    email = _get_authenticated_email(request)
    if email:
        return email
    target = request.url.path
    if request.url.query:
        target += f"?{request.url.query}"
    return _redirect_to_login(target)


def _get_event_by_slug(slug: str) -> sqlite3.Row | None:
    conn = get_connection()
    try:
        return conn.execute(
            f"SELECT {EVENT_COLUMNS} FROM events e WHERE e.slug = ?",
            (slug,),
        ).fetchone()
    finally:
        conn.close()


def _get_default_event() -> sqlite3.Row | None:
    conn = get_connection()
    try:
        row = conn.execute(
            f"""
            SELECT {EVENT_COLUMNS} FROM events e
            WHERE e.status = 'published' OR e.is_published = 1
            ORDER BY e.created_at ASC
            LIMIT 1
            """
        ).fetchone()
        if row:
            return row
        return conn.execute(
            f"SELECT {EVENT_COLUMNS} FROM events e ORDER BY e.created_at ASC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()


def _event_counts(event_id: str) -> tuple[int, int]:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked
            FROM attendees WHERE event_id = ?
            """,
            (event_id,),
        ).fetchone()
    finally:
        conn.close()
    return int(row["total"] or 0), int(row["checked"] or 0)


def _cover_html(row: sqlite3.Row, size_class: str = "") -> str:
    """Server-rendered cover: the organizer's image, or a generated typographic cover."""
    url = (row["cover_image_url"] or "").strip()
    name = html.escape(row["name"])
    if url:
        return (
            f'<div class="cover {size_class}"><img src="{html.escape(url)}" alt="" '
            f'loading="lazy" decoding="async" /></div>'
        )
    when = _when(row["starts_at"] or row["event_date"])
    tag = html.escape(f"{when['month']} {when['day']}".strip())
    return (
        f'<div class="cover cover-gen tone-{_cover_tone(row)} {size_class}" aria-hidden="true">'
        f'<span class="cover-date">{tag}</span>'
        f'<span class="cover-title">{name}</span></div>'
    )


def _event_context(event: sqlite3.Row) -> dict[str, str]:
    location = event["location_text"] or event["venue"] or "Location to be announced"
    raw_date = event["starts_at"] or event["event_date"] or ""
    when = _when(raw_date)
    starts_at_input = raw_date[:16] if isinstance(raw_date, str) and "T" in raw_date else ""
    location_type = event["location_type"] or "in_person"
    return {
        "EVENT_NAME": event["name"],
        "EVENT_DATE": str(when["short_label"]),
        "EVENT_DATE_LABEL": str(when["date_label"]),
        "EVENT_TIME_LABEL": str(when["time_label"] or "Time to be announced"),
        "EVENT_MONTH": str(when["month"] or "TBA"),
        "EVENT_DAY": str(when["day"] or "–"),
        "EVENT_STARTS_AT_INPUT": starts_at_input,
        "EVENT_VENUE": location,
        "EVENT_LOCATION_KIND": "Online event" if location_type == "online" else "In person",
        "EVENT_DESCRIPTION": event["description"] or "",
        "EVENT_COVER_IMAGE_URL": event["cover_image_url"] or "",
        "EVENT_COVER_TONE": str(_cover_tone(event)),
        "EVENT_CAPACITY": "" if event["capacity"] is None else str(event["capacity"]),
        "EVENT_LOCATION_TYPE": location_type,
        "EVENT_SLUG": event["slug"],
        "EVENT_STATUS": _event_status(event),
        "EVENT_DETAILS_URL": f"/e/{event['slug']}",
        "EVENT_SHARE_URL": _public_url(f"/e/{event['slug']}"),
        "EVENT_REGISTER_URL": f"/e/{event['slug']}#register",
        "REGISTER_ENDPOINT": f"/api/e/{event['slug']}/register",
        "CHECKIN_API_ENDPOINT": f"/api/e/{event['slug']}/checkin",
        "EVENT_CHECKIN_PAGE_URL": f"/e/{event['slug']}/checkin",
        "EVENT_MANAGE_URL": f"/manage/{event['slug']}",
        "EVENT_CALENDAR_URL": f"/e/{event['slug']}/calendar.ics",
    }


def _can_manage_event(event: sqlite3.Row, email: str | None) -> bool:
    if not email:
        return False
    owner = event["created_by"]
    return owner is None or owner == email


def _serialize_event(row: sqlite3.Row) -> dict[str, object]:
    starts_at = row["starts_at"] or row["event_date"]
    when = _when(starts_at)
    keys = row.keys()
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "starts_at": starts_at,
        "event_date": row["event_date"],
        "venue": row["venue"],
        "is_published": bool(row["is_published"]),
        "location_type": row["location_type"] or "in_person",
        "location_text": row["location_text"] or row["venue"],
        "description": row["description"] or "",
        "cover_image_url": row["cover_image_url"] or "",
        "cover_tone": _cover_tone(row),
        "capacity": row["capacity"],
        "status": _event_status(row),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "attendee_count": int(row["attendee_count"] or 0) if "attendee_count" in keys else 0,
        "checked_in_count": int(row["checked_in_count"] or 0) if "checked_in_count" in keys else 0,
        "date_label": when["date_label"],
        "time_label": when["time_label"],
        "short_label": when["short_label"],
        "month": when["month"],
        "day": when["day"],
        "weekday": when["weekday"],
        "is_past": when["is_past"],
        "details_url": f"/e/{row['slug']}",
        "manage_url": f"/manage/{row['slug']}",
        "register_url": f"/e/{row['slug']}#register",
        "checkin_url": f"/e/{row['slug']}/checkin",
    }


def _serialize_guest(row: sqlite3.Row) -> dict[str, object]:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "organization": row["organization"],
        "contact_number": row["contact_number"],
        "created_at": row["created_at"],
        "created_label": _format_timestamp(row["created_at"]),
        "checked_in_at": row["checked_in_at"],
        "checked_in_label": _format_timestamp(row["checked_in_at"]),
        "checked_in_by": row["checked_in_by"],
        "email_status": row["email_status"],
    }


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
              a.id, a.full_name, a.email, a.organization, a.contact_number, a.qr_path,
              e.slug, e.name AS event_name, e.event_date, e.starts_at, e.venue, e.location_text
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

    when = _when(row["starts_at"] or row["event_date"])
    date_text = str(when["date_label"])
    if when["time_label"]:
        date_text += f" · {when['time_label']}"
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "organization": row["organization"],
        "contact_number": row["contact_number"],
        "qr_path": row["qr_path"],
        "event_name": row["event_name"],
        "event_date": date_text,
        "event_venue": row["location_text"] or row["venue"],
        "ticket_url": _public_url(f"/e/{row['slug']}/ticket/{row['id']}"),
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


# ---------------------------------------------------------------------------
# Registration + check-in core
# ---------------------------------------------------------------------------


async def _register_for_event(
    event: sqlite3.Row, request: Request, background_tasks: BackgroundTasks
) -> JSONResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"register:{client_ip}", limit=20, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many attempts. Please wait a minute and try again."},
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
                message = str(issue.get("msg", "Invalid value"))
                if field == "email":
                    message = "Enter a valid email address, like name@example.com."
                elif issue.get("type") == "missing":
                    message = "This field is required."
                errors[field] = message.removeprefix("Value error, ")
        return JSONResponse(status_code=422, content={"errors": errors})

    attendee_id = uuid4().hex
    created_at = _now_iso()

    conn = get_connection()
    qr_path: str | None = None
    try:
        capacity = event["capacity"]
        if capacity:
            taken = conn.execute(
                "SELECT COUNT(*) FROM attendees WHERE event_id = ?", (event["id"],)
            ).fetchone()[0]
            if taken >= capacity:
                return JSONResponse(
                    status_code=409,
                    content={"message": "Sorry, this event is full.", "field": "capacity"},
                )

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
        conn.execute("UPDATE attendees SET qr_path = ? WHERE id = ?", (qr_path, attendee_id))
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
            content={"message": "We couldn't create your ticket. Please try again."},
        )
    finally:
        conn.close()

    background_tasks.add_task(_send_ticket_background, attendee_id)
    return JSONResponse(
        content={
            "id": attendee_id,
            "message": "Registration successful.",
            "ticket_url": f"/e/{event['slug']}/ticket/{attendee_id}",
        }
    )


def _checkin_denied(event: sqlite3.Row, request: Request) -> JSONResponse | None:
    """Door access: the signed-in owner, or anyone holding the event PIN."""
    if _can_manage_event(event, _get_authenticated_email(request)):
        return None

    client_ip = request.client.host if request.client else "unknown"
    provided_pin = request.headers.get("X-Halika-Pin", "")
    expected_pin = event["checkin_pin"]
    if expected_pin and hmac.compare_digest(provided_pin, expected_pin):
        return None

    if not rate_limiter.allow(f"checkin-pin:{client_ip}", limit=10, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many wrong PIN attempts. Please wait a minute."},
        )
    return JSONResponse(status_code=401, content={"message": "That PIN didn't work. Check it with the organizer."})


def _mark_checked_in(event: sqlite3.Row, attendee_id: str, device: str | None) -> JSONResponse:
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

        now = _now_iso()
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
                    "id": attendee_id,
                    "name": row["full_name"],
                    "organization": row["organization"],
                    "checked_in_at": now,
                    "checked_in_label": _format_timestamp(now),
                }
            )

        existing = conn.execute(
            """
            SELECT full_name, organization, checked_in_at, checked_in_by
            FROM attendees
            WHERE id = ? AND event_id = ?
            """,
            (attendee_id, event["id"]),
        ).fetchone()
        return JSONResponse(
            content={
                "status": "already",
                "id": attendee_id,
                "name": existing["full_name"],
                "organization": existing["organization"],
                "checked_in_at": existing["checked_in_at"],
                "checked_in_label": _format_timestamp(existing["checked_in_at"]),
                "checked_in_by": existing["checked_in_by"],
            }
        )
    finally:
        conn.close()


async def _checkin_for_event(event: sqlite3.Row, request: Request) -> JSONResponse:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"checkin:{client_ip}", limit=60, window_seconds=60):
        return JSONResponse(
            status_code=429,
            content={"message": "Too many requests. Please try again in a minute."},
        )

    denied = _checkin_denied(event, request)
    if denied:
        return denied

    try:
        data = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})
    if not isinstance(data, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    device = str(data.get("device", "")).strip()[:40] or None
    attendee_id = str(data.get("attendee_id", "")).strip()

    if attendee_id:
        if not HEX32_RE.fullmatch(attendee_id):
            return JSONResponse(content={"status": "invalid"})
        return _mark_checked_in(event, attendee_id, device)

    parsed = parse_payload(str(data.get("payload", "")))
    if not parsed:
        return JSONResponse(content={"status": "invalid"})

    payload_event_id, payload_attendee_id = parsed
    if payload_event_id != event["id"]:
        return JSONResponse(content={"status": "invalid"})

    return _mark_checked_in(event, payload_attendee_id, device)


def _set_auth_cookie(response: JSONResponse, email: str) -> None:
    token = create_session_token(email)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        secure=get_settings().base_url.startswith("https://"),
        max_age=12 * 60 * 60,
    )


def _owned_event_or_error(slug: str, request: Request) -> tuple[sqlite3.Row, str] | JSONResponse:
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    if not _can_manage_event(event, auth):
        return JSONResponse(status_code=403, content={"message": "Only the host can do this."})
    return event, auth


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code != 404:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.detail or "Request failed."})

    if request.url.path.startswith("/api"):
        return JSONResponse(status_code=404, content={"message": "Not found."})

    return _not_found_page(request.url.path)


# ---------------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------------


@app.get("/api/auth/me")
def auth_me(request: Request):
    email = _get_authenticated_email(request)
    return JSONResponse(content={"authenticated": bool(email), "email": email})


@app.get("/")
def landing_page():
    return HTMLResponse(render_template("landing.html", {}))


@app.get("/404")
def page_404():
    return _not_found_page("/404")


@app.get("/login")
def login_page(request: Request, next: str = "/events", mode: str = "signin"):
    if _get_authenticated_email(request):
        return RedirectResponse(url=_safe_next(next), status_code=307)
    return HTMLResponse(
        render_template(
            "login.html",
            {"NEXT_URL": _safe_next(next), "MODE": "signup" if mode == "signup" else "signin"},
        )
    )


@app.get("/discover")
def discover_page():
    return HTMLResponse(render_template("discover.html", {}))


@app.get("/api/discover")
def discover_events(limit: int = 12):
    max_limit = max(1, min(int(limit or 12), 30))
    today = _today_key()

    conn = get_connection()
    try:
        rows = conn.execute(
            f"""
            SELECT {EVENT_COLUMNS},
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            WHERE e.status = 'published'
              AND COALESCE(e.starts_at, e.event_date) >= ?
            GROUP BY e.id
            ORDER BY COALESCE(e.starts_at, e.event_date) ASC
            LIMIT ?
            """,
            (today, max_limit),
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(content={"events": [_serialize_event(row) for row in rows]})


@app.get("/e/{slug}")
def event_details_page(slug: str, request: Request):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}")

    email = _get_authenticated_email(request)
    can_manage = _can_manage_event(event, email)
    status = _event_status(event)
    if status != "published" and not can_manage:
        return _not_found_page(f"/e/{slug}")

    total, _ = _event_counts(event["id"])
    capacity = event["capacity"]
    when = _when(event["starts_at"] or event["event_date"])

    if status == "archived":
        reg_state = "archived"
    elif status == "draft":
        reg_state = "draft"
    elif when["is_past"]:
        reg_state = "ended"
    elif capacity and total >= capacity:
        reg_state = "full"
    else:
        reg_state = "open"

    if capacity:
        left = max(capacity - total, 0)
        spots = f"{left} of {capacity} spots left" if left else "No spots left"
    else:
        spots = ""

    going = f"{total} going" if total != 1 else "1 going"

    return HTMLResponse(
        render_template(
            "event-details.html",
            {
                **_event_context(event),
                "CAN_MANAGE": "1" if can_manage else "0",
                "REG_STATE": reg_state,
                "SPOTS_LABEL": spots,
                "GOING_LABEL": going,
            },
        ).replace("{{COVER_HTML}}", _cover_html(event, "cover-square"))
    )


@app.get("/e/{slug}/register")
def event_register_page(slug: str):
    return RedirectResponse(url=f"/e/{slug}#register", status_code=307)


@app.get("/e/{slug}/success")
def event_success_page(slug: str):
    return RedirectResponse(url=f"/e/{slug}", status_code=307)


@app.get("/e/{slug}/ticket/{attendee_id}")
def ticket_page(slug: str, attendee_id: str):
    if not HEX32_RE.fullmatch(attendee_id):
        return _not_found_page(f"/e/{slug}/ticket")
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}/ticket")

    conn = get_connection()
    try:
        guest = conn.execute(
            "SELECT id, full_name, email, checked_in_at FROM attendees WHERE id = ? AND event_id = ?",
            (attendee_id, event["id"]),
        ).fetchone()
    finally:
        conn.close()
    if not guest:
        return _not_found_page(f"/e/{slug}/ticket")

    first_name = guest["full_name"].split()[0] if guest["full_name"].split() else guest["full_name"]
    return HTMLResponse(
        render_template(
            "ticket.html",
            {
                **_event_context(event),
                "GUEST_NAME": guest["full_name"],
                "GUEST_FIRST_NAME": first_name,
                "GUEST_EMAIL": guest["email"],
                "QR_URL": f"/qr/{guest['id']}.png",
                "TICKET_CODE": guest["id"][:8].upper(),
                "CHECKED_IN": "1" if guest["checked_in_at"] else "0",
            },
        ).replace("{{COVER_HTML}}", _cover_html(event, "cover-wide"))
    )


def _ics_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


@app.get("/e/{slug}/calendar.ics")
def event_calendar(slug: str):
    event = _get_event_by_slug(slug)
    if not event or _event_status(event) != "published":
        return _not_found_page(f"/e/{slug}/calendar.ics")

    dt, has_time = _parse_when(event["starts_at"] or event["event_date"])
    if not dt:
        return _not_found_page(f"/e/{slug}/calendar.ics")

    if has_time:
        start = f"DTSTART:{dt:%Y%m%dT%H%M%S}"
        end = f"DTEND:{dt + timedelta(hours=2):%Y%m%dT%H%M%S}"
    else:
        start = f"DTSTART;VALUE=DATE:{dt:%Y%m%d}"
        end = f"DTEND;VALUE=DATE:{dt + timedelta(days=1):%Y%m%d}"

    body = "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Halika//Events//EN",
            "BEGIN:VEVENT",
            f"UID:{event['id']}@halika",
            f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
            start,
            end,
            f"SUMMARY:{_ics_escape(event['name'])}",
            f"LOCATION:{_ics_escape(event['location_text'] or event['venue'] or '')}",
            f"DESCRIPTION:{_ics_escape((event['description'] or '')[:500])}",
            f"URL:{_public_url('/e/' + event['slug'])}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
    return Response(
        content=body,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{event["slug"]}.ics"'},
    )


@app.get("/e/{slug}/checkin")
def event_checkin_page(slug: str, request: Request):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}/checkin")
    is_host = _can_manage_event(event, _get_authenticated_email(request))
    return HTMLResponse(
        render_template("checkin.html", {**_event_context(event), "IS_HOST": "1" if is_host else "0"})
    )


@app.post("/api/e/{slug}/register")
async def register_for_event(slug: str, request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event or event["status"] != "published":
        return JSONResponse(status_code=404, content={"message": "Registration is not open for this event."})
    return await _register_for_event(event, request, background_tasks)


@app.post("/api/e/{slug}/checkin")
async def checkin_for_event(slug: str, request: Request) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return await _checkin_for_event(event, request)


@app.post("/api/e/{slug}/checkin/verify")
def checkin_verify(slug: str, request: Request) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    denied = _checkin_denied(event, request)
    if denied:
        return denied
    total, checked = _event_counts(event["id"])
    return JSONResponse(content={"ok": True, "total": total, "checked_in": checked})


@app.get("/api/e/{slug}/checkin/guests")
def checkin_guest_search(slug: str, request: Request, q: str = "") -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    denied = _checkin_denied(event, request)
    if denied:
        return denied

    term = q.strip().lower()
    total, checked = _event_counts(event["id"])
    if len(term) < 2:
        return JSONResponse(content={"guests": [], "total": total, "checked_in": checked})

    like = f"%{term}%"
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, full_name, email, organization, contact_number, created_at,
                   checked_in_at, checked_in_by, email_status
            FROM attendees
            WHERE event_id = ?
              AND (LOWER(full_name) LIKE ? OR LOWER(email) LIKE ? OR LOWER(organization) LIKE ?)
            ORDER BY full_name COLLATE NOCASE
            LIMIT 20
            """,
            (event["id"], like, like, like),
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(
        content={
            "guests": [
                {
                    "id": r["id"],
                    "full_name": r["full_name"],
                    "organization": r["organization"],
                    "checked_in_at": r["checked_in_at"],
                    "checked_in_label": _format_timestamp(r["checked_in_at"]),
                }
                for r in rows
            ],
            "total": total,
            "checked_in": checked,
        }
    )


@app.get("/qr/{attendee_id}.png")
def get_qr(attendee_id: str):
    if not HEX32_RE.fullmatch(attendee_id):
        return JSONResponse(status_code=404, content={"message": "QR not found."})

    qr_file = BASE_DIR / "qrcodes" / f"{attendee_id}.png"
    if not qr_file.exists():
        return JSONResponse(status_code=404, content={"message": "QR not found."})
    return FileResponse(qr_file)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


@app.post("/api/auth/signup")
async def auth_signup(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    next_url = _safe_next(str(body.get("next", "/events")))

    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return JSONResponse(status_code=422, content={"errors": {"email": "Enter a valid email address."}})
    if len(password) < 8:
        return JSONResponse(
            status_code=422, content={"errors": {"password": "Use at least 8 characters."}}
        )

    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO organizers (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (uuid4().hex, email, hash_password(password), _now_iso()),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return JSONResponse(
            status_code=409,
            content={"errors": {"email": "An account with this email already exists. Sign in instead."}},
        )
    finally:
        conn.close()

    response = JSONResponse(content={"message": "ok", "next": next_url})
    _set_auth_cookie(response, email)
    return response


@app.post("/api/auth/login")
async def auth_login(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    next_url = _safe_next(str(body.get("next", "/events")))

    if not email or not password:
        return JSONResponse(status_code=422, content={"message": "Enter your email and password."})

    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(f"login:{client_ip}", limit=15, window_seconds=60):
        return JSONResponse(status_code=429, content={"message": "Too many attempts. Wait a minute and try again."})

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT email, password_hash FROM organizers WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()

    if not row or not verify_password(password, row["password_hash"]):
        return JSONResponse(status_code=401, content={"message": "That email and password don't match."})

    response = JSONResponse(content={"message": "ok", "next": next_url})
    _set_auth_cookie(response, email)
    return response


@app.post("/api/auth/logout")
def auth_logout():
    response = JSONResponse(content={"message": "ok"})
    response.delete_cookie(COOKIE_NAME)
    return response


# ---------------------------------------------------------------------------
# Organizer pages
# ---------------------------------------------------------------------------


@app.get("/events/new")
def create_event_page(request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return HTMLResponse(render_template("create-event.html", {"USER_EMAIL": auth}))


@app.get("/create")
def create_event_alias_page(request: Request):
    return RedirectResponse(url="/events/new", status_code=307)


@app.get("/events")
def events_home(request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return RedirectResponse(url="/events/upcoming", status_code=307)


@app.get("/events/{tab}")
def events_tab_page(tab: str, request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    tab = tab.lower()
    if tab not in ALLOWED_TABS or tab == "mine":
        return RedirectResponse(url="/events/upcoming", status_code=307)
    return HTMLResponse(render_template("events-tabs.html", {"ACTIVE_TAB": tab, "USER_EMAIL": auth}))


@app.get("/manage/{slug}")
def manage_page(slug: str, request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    event = _get_event_by_slug(slug)
    if not event or not _can_manage_event(event, auth):
        return _not_found_page(f"/manage/{slug}")
    return HTMLResponse(
        render_template("manage.html", {**_event_context(event), "USER_EMAIL": auth})
    )


@app.get("/api/events")
def list_events(request: Request, tab: str = "mine"):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    tab = tab.lower()
    if tab not in ALLOWED_TABS:
        tab = "mine"

    today = _today_key()
    where = ["(e.created_by = ? OR e.created_by IS NULL)"]
    params: list[object] = [auth]

    if tab == "upcoming":
        where.append("e.status = 'published'")
        where.append("COALESCE(e.starts_at, e.event_date) >= ?")
        params.append(today)
        order_clause = "COALESCE(e.starts_at, e.event_date) ASC"
    elif tab == "past":
        where.append(
            "(e.status = 'archived' OR (e.status = 'published' AND COALESCE(e.starts_at, e.event_date) < ?))"
        )
        params.append(today)
        order_clause = "COALESCE(e.starts_at, e.event_date) DESC"
    elif tab == "drafts":
        where.append("e.status = 'draft'")
        order_clause = "e.created_at DESC"
    else:
        order_clause = "e.created_at DESC"

    conn = get_connection()
    try:
        rows = conn.execute(
            f"""
            SELECT {EVENT_COLUMNS},
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            WHERE {' AND '.join(where)}
            GROUP BY e.id
            ORDER BY {order_clause}
            """,
            tuple(params),
        ).fetchall()

        counts = conn.execute(
            """
            SELECT
              SUM(CASE WHEN status = 'published' AND COALESCE(starts_at, event_date) >= ? THEN 1 ELSE 0 END) AS upcoming,
              SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END) AS drafts,
              SUM(CASE WHEN status = 'archived' OR (status = 'published' AND COALESCE(starts_at, event_date) < ?) THEN 1 ELSE 0 END) AS past
            FROM events
            WHERE created_by = ? OR created_by IS NULL
            """,
            (today, today, auth),
        ).fetchone()
    finally:
        conn.close()

    return JSONResponse(
        content={
            "tab": tab,
            "events": [_serialize_event(row) for row in rows],
            "counts": {k: int(counts[k] or 0) for k in ("upcoming", "drafts", "past")},
        }
    )


def _validate_event_fields(
    body: dict[str, object], defaults: sqlite3.Row | None, allowed_status: tuple[str, ...]
) -> tuple[dict[str, object], dict[str, str]]:
    def pick(key: str, fallback: object = "") -> str:
        if key in body:
            return str(body.get(key) if body.get(key) is not None else "").strip()
        return str(fallback if fallback is not None else "").strip()

    d = defaults
    values: dict[str, object] = {
        "name": pick("name", d["name"] if d else ""),
        "starts_at": pick("starts_at", (d["starts_at"] or d["event_date"]) if d else ""),
        "location_type": pick("location_type", (d["location_type"] if d else "in_person") or "in_person").lower(),
        "location_text": pick("location_text", (d["location_text"] or d["venue"]) if d else ""),
        "description": pick("description", d["description"] if d else ""),
        "cover_image_url": pick("cover_image_url", d["cover_image_url"] if d else ""),
        "status": pick("status", _event_status(d) if d else "draft").lower(),
    }

    errors: dict[str, str] = {}

    raw_capacity = body.get("capacity", d["capacity"] if d else None)
    try:
        values["capacity"] = int(raw_capacity) if raw_capacity not in (None, "") else None  # type: ignore[arg-type]
    except (TypeError, ValueError):
        values["capacity"] = None
        errors["capacity"] = "Capacity must be a whole number."

    tone = _parse_tone(body.get("cover_tone")) if "cover_tone" in body else (d["cover_tone"] if d else None)
    values["cover_tone"] = tone

    name = str(values["name"])
    if len(name) < 3:
        errors["name"] = "Give your event a name (at least 3 characters)."
    elif len(name) > 140:
        errors["name"] = "Keep the name under 140 characters."
    if not values["starts_at"]:
        errors["starts_at"] = "Pick a date and start time."
    elif _parse_when(values["starts_at"])[0] is None:
        errors["starts_at"] = "Use a valid date and time."
    if values["location_type"] not in ("in_person", "online"):
        errors["location_type"] = "Choose in person or online."
    if not values["location_text"]:
        errors["location_text"] = (
            "Add a meeting link." if values["location_type"] == "online" else "Add a venue or address."
        )
    if values["status"] not in allowed_status:
        errors["status"] = "Unknown event status."
    capacity = values["capacity"]
    if isinstance(capacity, int) and capacity < 1:
        errors["capacity"] = "Capacity must be at least 1, or leave it empty for no limit."
    cover = str(values["cover_image_url"])
    if cover and not (cover.startswith("http://") or cover.startswith("https://") or cover.startswith("/")):
        errors["cover_image_url"] = "Paste a full image link starting with https://"
    return values, errors


def _create_event_from_payload(body: dict[str, object], creator_email: str) -> JSONResponse:
    values, errors = _validate_event_fields(body, None, ("draft", "published"))
    provided_slug = str(body.get("slug", "")).strip().lower()
    checkin_pin = str(body.get("checkin_pin", "")).strip()

    if errors:
        return JSONResponse(status_code=422, content={"errors": errors})

    slug_base = provided_slug or _slugify(str(values["name"]))
    if not SLUG_RE.fullmatch(slug_base):
        return JSONResponse(
            status_code=422,
            content={"errors": {"slug": "Slug must be 3-63 chars, lowercase letters, numbers, and hyphens."}},
        )

    if not checkin_pin:
        checkin_pin = f"{random.SystemRandom().randint(0, 999999):06d}"
    if len(checkin_pin) < 6:
        return JSONResponse(
            status_code=422,
            content={"errors": {"checkin_pin": "Check-in PIN must be at least 6 characters."}},
        )

    status = str(values["status"])
    conn = get_connection()
    try:
        slug = slug_base
        for _ in range(20):
            exists = conn.execute("SELECT 1 FROM events WHERE slug = ?", (slug,)).fetchone()
            if not exists:
                break
            slug = f"{slug_base[:54]}-{uuid4().hex[:6]}"
        else:
            return JSONResponse(status_code=409, content={"message": "Could not generate a unique event link."})

        now = _now_iso()
        conn.execute(
            """
            INSERT INTO events (
              id, slug, name, event_date, venue, checkin_pin, is_published, created_at,
              starts_at, location_type, location_text, description, cover_image_url,
              capacity, status, created_by, updated_at, cover_tone
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uuid4().hex,
                slug,
                values["name"],
                values["starts_at"],
                values["location_text"],
                checkin_pin,
                1 if status == "published" else 0,
                now,
                values["starts_at"],
                values["location_type"],
                values["location_text"],
                values["description"],
                values["cover_image_url"],
                values["capacity"],
                status,
                creator_email,
                now,
                values["cover_tone"],
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return JSONResponse(status_code=409, content={"message": "Event link already exists."})
    finally:
        conn.close()

    return JSONResponse(
        content={
            "message": "Event published." if status == "published" else "Draft saved.",
            "slug": slug,
            "status": status,
            "next": f"/manage/{slug}?created={status}",
        }
    )


@app.post("/api/events")
async def create_event(request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    return _create_event_from_payload(body, auth)


@app.get("/api/events/{slug}/manage")
def manage_event_data(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    total, checked = _event_counts(event["id"])
    conn = get_connection()
    try:
        recent = conn.execute(
            """
            SELECT id, full_name, email, organization, contact_number, created_at,
                   checked_in_at, checked_in_by, email_status
            FROM attendees WHERE event_id = ?
            ORDER BY created_at DESC LIMIT 5
            """,
            (event["id"],),
        ).fetchall()
    finally:
        conn.close()

    data = _serialize_event(event)
    data.update(
        {
            "attendee_count": total,
            "checked_in_count": checked,
            "checkin_pin": event["checkin_pin"],
            "share_url": _public_url(f"/e/{event['slug']}"),
            "checkin_share_url": _public_url(f"/e/{event['slug']}/checkin"),
            "recent_guests": [_serialize_guest(r) for r in recent],
        }
    )
    return JSONResponse(content={"event": data})


@app.patch("/api/events/{slug}")
async def update_event(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    values, errors = _validate_event_fields(body, event, ("draft", "published", "archived"))
    if errors:
        return JSONResponse(status_code=422, content={"errors": errors})

    status = str(values["status"])
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE events
            SET name = ?, starts_at = ?, event_date = ?, location_type = ?, location_text = ?,
                venue = ?, description = ?, cover_image_url = ?, capacity = ?, status = ?,
                is_published = ?, updated_at = ?, cover_tone = ?
            WHERE slug = ?
            """,
            (
                values["name"],
                values["starts_at"],
                values["starts_at"],
                values["location_type"],
                values["location_text"],
                values["location_text"],
                values["description"],
                values["cover_image_url"],
                values["capacity"],
                status,
                1 if status == "published" else 0,
                _now_iso(),
                values["cover_tone"],
                slug,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Changes saved.", "status": status})


@app.post("/api/events/{slug}/archive")
def archive_event(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned

    conn = get_connection()
    try:
        conn.execute(
            "UPDATE events SET status = 'archived', is_published = 0, updated_at = ? WHERE slug = ?",
            (_now_iso(), slug),
        )
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event archived."})


@app.delete("/api/events/{slug}")
def delete_event(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    conn = get_connection()
    try:
        conn.execute("DELETE FROM attendees WHERE event_id = ?", (event["id"],))
        conn.execute("DELETE FROM events WHERE id = ?", (event["id"],))
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event deleted."})


def _guest_rows(event_id: str) -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT id, full_name, email, organization, contact_number, created_at,
                   checked_in_at, checked_in_by, email_status
            FROM attendees
            WHERE event_id = ?
            ORDER BY created_at DESC
            """,
            (event_id,),
        ).fetchall()
    finally:
        conn.close()


@app.get("/api/events/{slug}/guests")
def list_guests(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned
    rows = _guest_rows(event["id"])
    return JSONResponse(content={"guests": [_serialize_guest(r) for r in rows]})


@app.get("/api/events/{slug}/guests.csv")
def export_guests(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["Full Name", "Email", "Organization", "Contact Number", "Registered At", "Checked In At", "Checked In By"]
    )
    for r in _guest_rows(event["id"]):
        writer.writerow(
            [
                r["full_name"],
                r["email"],
                r["organization"],
                r["contact_number"],
                r["created_at"],
                r["checked_in_at"] or "",
                r["checked_in_by"] or "",
            ]
        )
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{event["slug"]}-guests.csv"'},
    )


@app.post("/api/events/{slug}/guests/{attendee_id}/checkin")
def host_checkin_guest(slug: str, attendee_id: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned
    if not HEX32_RE.fullmatch(attendee_id):
        return JSONResponse(status_code=404, content={"message": "Guest not found."})
    return _mark_checked_in(event, attendee_id, "Host")


@app.delete("/api/events/{slug}/guests/{attendee_id}/checkin")
def host_undo_checkin(slug: str, attendee_id: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    conn = get_connection()
    try:
        update = conn.execute(
            "UPDATE attendees SET checked_in_at = NULL, checked_in_by = NULL WHERE id = ? AND event_id = ?",
            (attendee_id, event["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    if update.rowcount != 1:
        return JSONResponse(status_code=404, content={"message": "Guest not found."})
    return JSONResponse(content={"status": "undone"})


# ---------------------------------------------------------------------------
# Legacy single-event + admin compatibility
# ---------------------------------------------------------------------------


@app.get("/success")
def legacy_success():
    event = _get_default_event()
    if not event:
        return RedirectResponse(url="/", status_code=307)
    return RedirectResponse(url=f"/e/{event['slug']}", status_code=307)


@app.get("/checkin")
def legacy_checkin():
    event = _get_default_event()
    if not event:
        return RedirectResponse(url="/", status_code=307)
    return RedirectResponse(url=f"/e/{event['slug']}/checkin", status_code=307)


@app.post("/api/register")
async def legacy_register(request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    event = _get_default_event()
    if not event:
        return JSONResponse(status_code=404, content={"message": "No event available."})
    return await _register_for_event(event, request, background_tasks)


@app.post("/api/checkin")
async def legacy_checkin_api(request: Request) -> JSONResponse:
    event = _get_default_event()
    if not event:
        return JSONResponse(status_code=404, content={"message": "No event available."})
    return await _checkin_for_event(event, request)


@app.get("/admin/login")
def admin_login_redirect():
    return RedirectResponse(url="/login", status_code=307)


@app.post("/api/admin/login")
async def admin_login_alias(request: Request):
    return await auth_login(request)


@app.post("/api/admin/logout")
def admin_logout_alias():
    return auth_logout()


@app.get("/admin/events")
def admin_events_redirect(request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return RedirectResponse(url="/events/upcoming", status_code=307)


@app.get("/admin/e/{slug}/attendees")
def admin_attendees_redirect(slug: str, request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return RedirectResponse(url=f"/manage/{slug}#guests", status_code=307)


@app.get("/api/admin/events")
def admin_list_events_alias(request: Request):
    return list_events(request, tab="mine")


@app.post("/api/admin/events")
async def admin_create_event_alias(request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    if "starts_at" not in body:
        body = {
            "slug": body.get("slug", ""),
            "name": body.get("name", ""),
            "starts_at": body.get("event_date", ""),
            "location_type": "in_person",
            "location_text": body.get("venue", ""),
            "description": "",
            "cover_image_url": "",
            "capacity": None,
            "status": "published" if bool(body.get("is_published", True)) else "draft",
            "checkin_pin": body.get("checkin_pin", ""),
        }

    return _create_event_from_payload(body, auth)


@app.get("/api/admin/events/{slug}/attendees")
def admin_event_attendees(slug: str, request: Request):
    owned = _owned_event_or_error(slug, request)
    if isinstance(owned, JSONResponse):
        return owned
    event, _ = owned

    return JSONResponse(
        content={
            "event": {
                "slug": event["slug"],
                "name": event["name"],
                "event_date": event["starts_at"] or event["event_date"],
                "venue": event["location_text"] or event["venue"],
            },
            "attendees": [_serialize_guest(r) for r in _guest_rows(event["id"])],
        }
    )

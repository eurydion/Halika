from __future__ import annotations

import hmac
import html
import random
import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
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


def _not_found_page(path: str = "") -> HTMLResponse:
    return HTMLResponse(
        render_template("404.html", {"REQUEST_PATH": path or "unknown"}),
        status_code=404,
    )


def _safe_next(next_url: str | None) -> str:
    if not next_url:
        return "/events/mine"
    next_url = next_url.strip()
    if not next_url.startswith("/") or next_url.startswith("//"):
        return "/events/mine"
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
        return JSONResponse(status_code=401, content={"message": "Unauthorized."})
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
            """
            SELECT
              id, slug, name, event_date, venue, checkin_pin, is_published, created_at,
              starts_at, location_type, location_text, description, cover_image_url,
              capacity, status, created_by, updated_at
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
            SELECT
              id, slug, name, event_date, venue, checkin_pin, is_published, created_at,
              starts_at, location_type, location_text, description, cover_image_url,
              capacity, status, created_by, updated_at
            FROM events
            WHERE status = 'published' OR is_published = 1
            ORDER BY created_at ASC
            LIMIT 1
            """
        ).fetchone()
        if row:
            return row
        return conn.execute(
            """
            SELECT
              id, slug, name, event_date, venue, checkin_pin, is_published, created_at,
              starts_at, location_type, location_text, description, cover_image_url,
              capacity, status, created_by, updated_at
            FROM events
            ORDER BY created_at ASC
            LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()


def _event_context(event: sqlite3.Row) -> dict[str, str]:
    location = event["location_text"] or event["venue"] or "TBD"
    display_date = event["starts_at"] or event["event_date"] or "TBD"
    starts_at_input = ""
    if isinstance(display_date, str) and "T" in display_date:
        starts_at_input = display_date[:16]
    return {
        "EVENT_NAME": event["name"],
        "EVENT_DATE": display_date,
        "EVENT_STARTS_AT_INPUT": starts_at_input,
        "EVENT_VENUE": location,
        "EVENT_DESCRIPTION": event["description"] or "",
        "EVENT_COVER_IMAGE_URL": event["cover_image_url"] or "",
        "EVENT_CAPACITY": "" if event["capacity"] is None else str(event["capacity"]),
        "EVENT_LOCATION_TYPE": event["location_type"] or "in_person",
        "EVENT_SLUG": event["slug"],
        "EVENT_DETAILS_URL": f"/e/{event['slug']}",
        "EVENT_REGISTER_URL": f"/e/{event['slug']}/register",
        "REGISTER_ENDPOINT": f"/api/e/{event['slug']}/register",
        "SUCCESS_URL": f"/e/{event['slug']}/success",
        "CHECKIN_API_ENDPOINT": f"/api/e/{event['slug']}/checkin",
        "EVENT_CHECKIN_PAGE_URL": f"/e/{event['slug']}/checkin",
    }


def _can_manage_event(event: sqlite3.Row, email: str | None) -> bool:
    if not email:
        return False
    owner = event["created_by"]
    return owner is None or owner == email


def _serialize_event(row: sqlite3.Row) -> dict[str, object]:
    starts_at = row["starts_at"] or row["event_date"]
    status = row["status"] or ("published" if row["is_published"] else "draft")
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
        "capacity": row["capacity"],
        "status": status,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "attendee_count": int(row["attendee_count"] or 0),
        "checked_in_count": int(row["checked_in_count"] or 0),
        "details_url": f"/e/{row['slug']}",
        "register_url": f"/e/{row['slug']}/register",
        "checkin_url": f"/e/{row['slug']}/checkin",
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
              a.id,
              a.full_name,
              a.email,
              a.organization,
              a.contact_number,
              a.qr_path,
              e.name AS event_name,
              e.event_date,
              e.starts_at,
              e.venue,
              e.location_text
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
        "event_date": row["starts_at"] or row["event_date"],
        "event_venue": row["location_text"] or row["venue"],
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
            content={"message": "Failed to create registration ticket. Please try again."},
        )
    finally:
        conn.close()

    background_tasks.add_task(_send_ticket_background, attendee_id)
    return JSONResponse(content={"id": attendee_id, "message": "Registration successful."})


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


def _set_auth_cookie(response: JSONResponse, email: str) -> None:
    token = create_session_token(email)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=12 * 60 * 60,
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code != 404:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.detail or "Request failed."})

    if request.url.path.startswith("/api"):
        return JSONResponse(status_code=404, content={"message": "Not found."})

    return _not_found_page(request.url.path)


@app.get("/api/auth/me")
def auth_me(request: Request):
    email = _get_authenticated_email(request)
    return JSONResponse(content={"authenticated": bool(email), "email": email})


@app.get("/")
def landing_page(request: Request):
    email = _get_authenticated_email(request)
    return HTMLResponse(
        render_template(
            "landing.html",
            {
                "PRIMARY_CTA": "/events/new",
                "DISCOVER_URL": "/discover",
                "SIGNIN_URL": "/login",
                "DASHBOARD_URL": "/events/mine",
                "AUTHENTICATED": "1" if email else "0",
            },
        )
    )


@app.get("/404")
def page_404():
    return _not_found_page("/404")


@app.get("/login")
def login_page(next: str = "/events/new"):
    return HTMLResponse(render_template("login.html", {"NEXT_URL": _safe_next(next)}))


@app.get("/discover")
def discover_page(request: Request):
    email = _get_authenticated_email(request)
    return HTMLResponse(
        render_template(
            "discover.html",
            {
                "DISCOVER_URL": "/discover",
                "PRIMARY_CTA": "/events/new",
                "SIGNIN_URL": "/login",
                "DASHBOARD_URL": "/events/mine",
                "AUTHENTICATED": "1" if email else "0",
            },
        )
    )


@app.post("/api/auth/signup")
async def auth_signup(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    next_url = _safe_next(str(body.get("next", "/events/new")))

    if not email or "@" not in email:
        return JSONResponse(status_code=422, content={"message": "Enter a valid email address."})
    if len(password) < 8:
        return JSONResponse(status_code=422, content={"message": "Password must be at least 8 characters."})

    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO organizers (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (uuid4().hex, email, hash_password(password), datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return JSONResponse(status_code=409, content={"message": "An account with this email already exists."})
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
    next_url = _safe_next(str(body.get("next", "/events/mine")))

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

    response = JSONResponse(content={"message": "ok", "next": next_url})
    _set_auth_cookie(response, email)
    return response


@app.post("/api/auth/logout")
def auth_logout():
    response = JSONResponse(content={"message": "ok"})
    response.delete_cookie(COOKIE_NAME)
    return response


@app.get("/events/new")
def create_event_page(request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return HTMLResponse(render_template("create-event.html", {}))


@app.get("/create")
def create_event_alias_page(request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return HTMLResponse(render_template("create-event.html", {}))


@app.get("/events/{tab}")
def events_tab_page(tab: str, request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    tab = tab.lower()
    if tab not in ALLOWED_TABS:
        return RedirectResponse(url="/events/mine", status_code=307)
    return HTMLResponse(render_template("events-tabs.html", {"ACTIVE_TAB": tab}))


@app.get("/api/events")
def list_events(request: Request, tab: str = "mine"):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    tab = tab.lower()
    if tab not in ALLOWED_TABS:
        tab = "mine"

    now = datetime.now(timezone.utc).isoformat()
    where = ["(e.created_by = ? OR e.created_by IS NULL)"]
    params: list[object] = [auth]

    if tab == "upcoming":
        where.append("e.status = 'published'")
        where.append("COALESCE(e.starts_at, e.event_date) >= ?")
        params.append(now)
        order_clause = "COALESCE(e.starts_at, e.event_date) ASC"
    elif tab == "past":
        where.append("e.status = 'published'")
        where.append("COALESCE(e.starts_at, e.event_date) < ?")
        params.append(now)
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
            SELECT
              e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
              e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at,
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            WHERE {' AND '.join(where)}
            GROUP BY
              e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
              e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at
            ORDER BY {order_clause}
            """,
            tuple(params),
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(content={"tab": tab, "events": [_serialize_event(row) for row in rows]})


@app.get("/api/discover")
def discover_events(limit: int = 12):
    max_limit = max(1, min(int(limit or 12), 30))
    now = datetime.now(timezone.utc).isoformat()

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
              e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
              e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at,
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            WHERE e.status = 'published'
              AND COALESCE(e.starts_at, e.event_date) >= ?
            GROUP BY
              e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
              e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at
            ORDER BY COALESCE(e.starts_at, e.event_date) ASC
            LIMIT ?
            """,
            (now, max_limit),
        ).fetchall()

        if not rows:
            rows = conn.execute(
                """
                SELECT
                  e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
                  e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
                  e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at,
                  COUNT(a.id) AS attendee_count,
                  SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
                FROM events e
                LEFT JOIN attendees a ON a.event_id = e.id
                WHERE e.status = 'published'
                GROUP BY
                  e.id, e.slug, e.name, e.event_date, e.venue, e.checkin_pin, e.is_published,
                  e.created_at, e.starts_at, e.location_type, e.location_text, e.description,
                  e.cover_image_url, e.capacity, e.status, e.created_by, e.updated_at
                ORDER BY COALESCE(e.starts_at, e.event_date) DESC
                LIMIT ?
                """,
                (max_limit,),
            ).fetchall()
    finally:
        conn.close()

    return JSONResponse(content={"events": [_serialize_event(row) for row in rows]})


def _create_event_from_payload(body: dict[str, object], creator_email: str) -> JSONResponse:

    name = str(body.get("name", "")).strip()
    starts_at = str(body.get("starts_at", "")).strip()
    location_type = str(body.get("location_type", "in_person")).strip().lower()
    location_text = str(body.get("location_text", "")).strip()
    description = str(body.get("description", "")).strip()
    cover_image_url = str(body.get("cover_image_url", "")).strip()
    status = str(body.get("status", "draft")).strip().lower()
    provided_slug = str(body.get("slug", "")).strip().lower()
    checkin_pin = str(body.get("checkin_pin", "")).strip()

    try:
        capacity = int(body.get("capacity")) if body.get("capacity") not in (None, "") else None
    except Exception:
        return JSONResponse(status_code=422, content={"errors": {"capacity": "Capacity must be a number."}})

    errors: dict[str, str] = {}
    if len(name) < 3:
        errors["name"] = "Event name must be at least 3 characters."
    if not starts_at:
        errors["starts_at"] = "Date and time are required."
    if location_type not in ("in_person", "online"):
        errors["location_type"] = "Location type must be in_person or online."
    if not location_text:
        errors["location_text"] = "Location is required."
    if status not in ("draft", "published"):
        errors["status"] = "Status must be draft or published."
    if capacity is not None and capacity < 1:
        errors["capacity"] = "Capacity must be at least 1."
    if cover_image_url and not (
        cover_image_url.startswith("http://")
        or cover_image_url.startswith("https://")
        or cover_image_url.startswith("/")
    ):
        errors["cover_image_url"] = "Cover image must be an absolute URL or root-relative path."
    if errors:
        return JSONResponse(status_code=422, content={"errors": errors})

    slug_base = provided_slug or _slugify(name)
    if not SLUG_RE.fullmatch(slug_base):
        return JSONResponse(
            status_code=422,
            content={"errors": {"slug": "Slug must be 3-63 chars, lowercase letters, numbers, and hyphens."}},
        )

    if not checkin_pin:
        checkin_pin = f"{random.randint(0, 999999):06d}"
    if len(checkin_pin) < 6:
        return JSONResponse(
            status_code=422,
            content={"errors": {"checkin_pin": "Check-in PIN must be at least 6 characters."}},
        )

    conn = get_connection()
    try:
        slug = slug_base
        for _ in range(20):
            exists = conn.execute("SELECT 1 FROM events WHERE slug = ?", (slug,)).fetchone()
            if not exists:
                break
            slug = f"{slug_base[:54]}-{uuid4().hex[:8]}"
        else:
            return JSONResponse(status_code=409, content={"message": "Could not generate unique event slug."})

        now = datetime.now(timezone.utc).isoformat()
        event_id = uuid4().hex
        event_date = starts_at
        venue = location_text
        is_published = 1 if status == "published" else 0

        conn.execute(
            """
            INSERT INTO events (
              id, slug, name, event_date, venue, checkin_pin, is_published, created_at,
              starts_at, location_type, location_text, description, cover_image_url,
              capacity, status, created_by, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id,
                slug,
                name,
                event_date,
                venue,
                checkin_pin,
                is_published,
                now,
                starts_at,
                location_type,
                location_text,
                description,
                cover_image_url,
                capacity,
                status,
                creator_email,
                now,
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return JSONResponse(status_code=409, content={"message": "Event slug already exists."})
    finally:
        conn.close()

    toast = "published" if status == "published" else "saved"
    return JSONResponse(
        content={
            "message": "Event published." if status == "published" else "Draft saved.",
            "slug": slug,
            "status": status,
            "next": f"/events/{'upcoming' if status == 'published' else 'drafts'}?toast={toast}",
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


@app.patch("/api/events/{slug}")
async def update_event(slug: str, request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    if not _can_manage_event(event, auth):
        return JSONResponse(status_code=403, content={"message": "Forbidden."})

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})
    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    name = str(body.get("name", event["name"])).strip()
    starts_at = str(body.get("starts_at", event["starts_at"] or event["event_date"])).strip()
    location_type = str(body.get("location_type", event["location_type"] or "in_person")).strip().lower()
    location_text = str(body.get("location_text", event["location_text"] or event["venue"])).strip()
    description = str(body.get("description", event["description"] or "")).strip()
    cover_image_url = str(body.get("cover_image_url", event["cover_image_url"] or "")).strip()
    status = str(body.get("status", event["status"] or "published")).strip().lower()

    raw_capacity = body.get("capacity", event["capacity"])
    try:
        capacity = int(raw_capacity) if raw_capacity not in (None, "") else None
    except Exception:
        return JSONResponse(status_code=422, content={"errors": {"capacity": "Capacity must be a number."}})

    errors: dict[str, str] = {}
    if len(name) < 3:
        errors["name"] = "Event name must be at least 3 characters."
    if not starts_at:
        errors["starts_at"] = "Date and time are required."
    if location_type not in ("in_person", "online"):
        errors["location_type"] = "Location type must be in_person or online."
    if not location_text:
        errors["location_text"] = "Location is required."
    if status not in ("draft", "published", "archived"):
        errors["status"] = "Status must be draft, published, or archived."
    if capacity is not None and capacity < 1:
        errors["capacity"] = "Capacity must be at least 1."
    if cover_image_url and not (
        cover_image_url.startswith("http://")
        or cover_image_url.startswith("https://")
        or cover_image_url.startswith("/")
    ):
        errors["cover_image_url"] = "Cover image must be an absolute URL or root-relative path."
    if errors:
        return JSONResponse(status_code=422, content={"errors": errors})

    now = datetime.now(timezone.utc).isoformat()
    is_published = 1 if status == "published" else 0

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE events
            SET name = ?,
                starts_at = ?,
                event_date = ?,
                location_type = ?,
                location_text = ?,
                venue = ?,
                description = ?,
                cover_image_url = ?,
                capacity = ?,
                status = ?,
                is_published = ?,
                updated_at = ?
            WHERE slug = ?
            """,
            (
                name,
                starts_at,
                starts_at,
                location_type,
                location_text,
                location_text,
                description,
                cover_image_url,
                capacity,
                status,
                is_published,
                now,
                slug,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event updated.", "status": status})


@app.post("/api/events/{slug}/archive")
def archive_event(slug: str, request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    if not _can_manage_event(event, auth):
        return JSONResponse(status_code=403, content={"message": "Forbidden."})

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE events
            SET status = 'archived', is_published = 0, updated_at = ?
            WHERE slug = ?
            """,
            (datetime.now(timezone.utc).isoformat(), slug),
        )
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event archived."})


@app.delete("/api/events/{slug}")
def delete_event(slug: str, request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    if not _can_manage_event(event, auth):
        return JSONResponse(status_code=403, content={"message": "Forbidden."})

    conn = get_connection()
    try:
        conn.execute("DELETE FROM attendees WHERE event_id = ?", (event["id"],))
        conn.execute("DELETE FROM events WHERE id = ?", (event["id"],))
        conn.commit()
    finally:
        conn.close()

    return JSONResponse(content={"message": "Event deleted."})


@app.get("/e/{slug}")
def event_details_page(slug: str, request: Request):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}")

    email = _get_authenticated_email(request)
    can_manage = _can_manage_event(event, email)
    if event["status"] != "published" and not can_manage:
        return _not_found_page(f"/e/{slug}")

    return HTMLResponse(
        render_template(
            "event-details.html",
            {
                **_event_context(event),
                "CAN_MANAGE": "1" if can_manage else "0",
                "MANAGE_API_ENDPOINT": f"/api/events/{event['slug']}",
            },
        )
    )


@app.get("/e/{slug}/register")
def event_register_page(slug: str, request: Request):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}/register")

    email = _get_authenticated_email(request)
    can_manage = _can_manage_event(event, email)
    if event["status"] != "published" and not can_manage:
        return _not_found_page(f"/e/{slug}/register")

    return HTMLResponse(render_template("index.html", _event_context(event)))


@app.get("/e/{slug}/success")
def event_success_page(slug: str):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}/success")
    return HTMLResponse(render_template("success.html", _event_context(event)))


@app.get("/e/{slug}/checkin")
def event_checkin_page(slug: str):
    event = _get_event_by_slug(slug)
    if not event:
        return _not_found_page(f"/e/{slug}/checkin")
    return HTMLResponse(render_template("checkin.html", _event_context(event)))


@app.post("/api/e/{slug}/register")
async def register_for_event(slug: str, request: Request, background_tasks: BackgroundTasks) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event or event["status"] != "published":
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return await _register_for_event(event, request, background_tasks)


@app.post("/api/e/{slug}/checkin")
async def checkin_for_event(slug: str, request: Request) -> JSONResponse:
    event = _get_event_by_slug(slug)
    if not event:
        return JSONResponse(status_code=404, content={"message": "Event not found."})
    return await _checkin_for_event(event, request)


@app.get("/success")
def legacy_success():
    event = _get_default_event()
    if not event:
        return RedirectResponse(url="/", status_code=307)
    return RedirectResponse(url=f"/e/{event['slug']}/success", status_code=307)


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


@app.get("/qr/{attendee_id}.png")
def get_qr(attendee_id: str):
    if not HEX32_RE.fullmatch(attendee_id):
        return JSONResponse(status_code=404, content={"message": "QR not found."})

    qr_file = BASE_DIR / "qrcodes" / f"{attendee_id}.png"
    if not qr_file.exists():
        return JSONResponse(status_code=404, content={"message": "QR not found."})
    return FileResponse(qr_file)


# Backwards-compatible admin endpoints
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
    return RedirectResponse(url="/events/mine", status_code=307)


@app.get("/admin/e/{slug}/attendees")
def admin_attendees_redirect(slug: str, request: Request):
    auth = _require_auth_page(request)
    if isinstance(auth, RedirectResponse):
        return auth
    return RedirectResponse(url=f"/events/mine?focus={slug}", status_code=307)


@app.get("/api/admin/events")
def admin_list_events_alias(request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
              e.id, e.slug, e.name, e.event_date, e.venue, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text,
              e.description, e.cover_image_url, e.capacity, e.status, e.updated_at,
              COUNT(a.id) AS attendee_count,
              SUM(CASE WHEN a.checked_in_at IS NOT NULL THEN 1 ELSE 0 END) AS checked_in_count
            FROM events e
            LEFT JOIN attendees a ON a.event_id = e.id
            WHERE (e.created_by = ? OR e.created_by IS NULL)
            GROUP BY
              e.id, e.slug, e.name, e.event_date, e.venue, e.is_published,
              e.created_at, e.starts_at, e.location_type, e.location_text,
              e.description, e.cover_image_url, e.capacity, e.status, e.updated_at
            ORDER BY e.created_at DESC
            """,
            (auth,),
        ).fetchall()
    finally:
        conn.close()

    return JSONResponse(content={"events": [_serialize_event(row) for row in rows]})


@app.post("/api/admin/events")
async def admin_create_event_alias(request: Request):
    auth = _require_auth_json(request)
    if isinstance(auth, JSONResponse):
        return auth

    try:
        body = await request.json()
    except Exception:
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

    if not isinstance(body, dict):
        return JSONResponse(status_code=400, content={"message": "Invalid JSON payload."})

    return _create_event_from_payload(body, auth)


@app.get("/api/admin/events/{slug}/attendees")
def admin_event_attendees(slug: str, request: Request):
    auth = _require_auth_json(request)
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
                "event_date": event["starts_at"] or event["event_date"],
                "venue": event["location_text"] or event["venue"],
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

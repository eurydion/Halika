from __future__ import annotations

import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

from app.config import get_settings


def get_connection() -> sqlite3.Connection:
    settings = get_settings()
    db_path = Path(settings.db_path)
    if db_path.parent and str(db_path.parent) not in ("", "."):
        db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        _migrate_attendees_if_needed(conn)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                slug TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                event_date TEXT NOT NULL,
                venue TEXT NOT NULL,
                checkin_pin TEXT NOT NULL,
                is_published INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS organizers (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attendees (
                id TEXT PRIMARY KEY,
                event_id TEXT NOT NULL,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                organization TEXT NOT NULL,
                contact_number TEXT NOT NULL,
                qr_path TEXT,
                email_status TEXT NOT NULL DEFAULT 'pending',
                email_error TEXT,
                created_at TEXT NOT NULL,
                checked_in_at TEXT,
                checked_in_by TEXT,
                FOREIGN KEY(event_id) REFERENCES events(id)
            )
            """
        )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_attendees_event_email
            ON attendees(event_id, email)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_attendees_event_id
            ON attendees(event_id)
            """
        )

        _ensure_default_event(conn)

        conn.commit()
    finally:
        conn.close()


def _column_names(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {str(row[1]) for row in rows}


def _migrate_attendees_if_needed(conn: sqlite3.Connection) -> None:
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attendees'"
    ).fetchone()
    if not exists:
        return

    cols = _column_names(conn, "attendees")
    if "event_id" in cols:
        return

    conn.execute("ALTER TABLE attendees RENAME TO attendees_legacy")

    conn.execute(
        """
        CREATE TABLE attendees (
            id TEXT PRIMARY KEY,
            event_id TEXT NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            organization TEXT NOT NULL,
            contact_number TEXT NOT NULL,
            qr_path TEXT,
            email_status TEXT NOT NULL DEFAULT 'pending',
            email_error TEXT,
            created_at TEXT NOT NULL,
            checked_in_at TEXT,
            checked_in_by TEXT
        )
        """
    )

    default_event_id = _create_fallback_event(conn)

    conn.execute(
        """
        INSERT INTO attendees (
            id, event_id, full_name, email, organization, contact_number,
            qr_path, email_status, email_error, created_at, checked_in_at, checked_in_by
        )
        SELECT
            id, ?, full_name, email, organization, contact_number,
            qr_path, email_status, email_error, created_at, checked_in_at, checked_in_by
        FROM attendees_legacy
        """,
        (default_event_id,),
    )

    conn.execute("DROP TABLE attendees_legacy")


def _create_fallback_event(conn: sqlite3.Connection) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc).isoformat()
    event_id = uuid4().hex
    name = settings.legacy_event_name or "Halika Event"
    date = settings.legacy_event_date or "TBD"
    venue = settings.legacy_event_venue or "TBD"
    pin = settings.legacy_checkin_pin or "000000"
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id TEXT PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            event_date TEXT NOT NULL,
            venue TEXT NOT NULL,
            checkin_pin TEXT NOT NULL,
            is_published INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO events (id, slug, name, event_date, venue, checkin_pin, is_published, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (event_id, "default", name, date, venue, pin, now),
    )
    return event_id


def _ensure_default_event(conn: sqlite3.Connection) -> None:
    existing = conn.execute("SELECT id FROM events LIMIT 1").fetchone()
    if existing:
        return

    settings = get_settings()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO events (id, slug, name, event_date, venue, checkin_pin, is_published, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            uuid4().hex,
            "default",
            settings.legacy_event_name or "Halika Event",
            settings.legacy_event_date or "TBD",
            settings.legacy_event_venue or "TBD",
            settings.legacy_checkin_pin or "000000",
            now,
        ),
    )

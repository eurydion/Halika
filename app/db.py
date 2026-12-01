from __future__ import annotations

import sqlite3
from pathlib import Path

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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attendees (
                id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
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
        conn.commit()
    finally:
        conn.close()

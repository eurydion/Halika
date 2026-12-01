from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    event_name: str
    event_date: str
    event_venue: str
    base_url: str
    secret_key: str
    checkin_pin: str
    email_mode: str
    email_from: str
    email_from_name: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    db_path: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        event_name=os.getenv("EVENT_NAME", ""),
        event_date=os.getenv("EVENT_DATE", ""),
        event_venue=os.getenv("EVENT_VENUE", ""),
        base_url=os.getenv("BASE_URL", "http://localhost:8000"),
        secret_key=os.getenv("SECRET_KEY", ""),
        checkin_pin=os.getenv("CHECKIN_PIN", ""),
        email_mode=os.getenv("EMAIL_MODE", "console").strip().lower() or "console",
        email_from=os.getenv("EMAIL_FROM", ""),
        email_from_name=os.getenv("EMAIL_FROM_NAME", "Halika") or "Halika",
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        db_path=os.getenv("DB_PATH", "halika.db"),
    )

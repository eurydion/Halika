from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.qr import make_payload


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("EMAIL_MODE", "console")
    monkeypatch.setenv("EMAIL_FROM", "noreply@example.com")
    monkeypatch.setenv("EMAIL_FROM_NAME", "Halika")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-pass-123")
    monkeypatch.setenv("EVENT_NAME", "Default Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Hall A")
    monkeypatch.setenv("CHECKIN_PIN", "123456")
    get_settings.cache_clear()

    with TestClient(app) as test_client:
        yield test_client, db_path


def _login_admin(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/admin/login",
        json={"email": "admin@example.com", "password": "admin-pass-123"},
    )
    assert response.status_code == 200


def test_same_email_can_register_for_different_events(client):
    test_client, _ = client
    _login_admin(test_client)

    created = test_client.post(
        "/api/admin/events",
        json={
            "slug": "event-two",
            "name": "Event Two",
            "event_date": "2099-02-01",
            "venue": "Hall B",
            "checkin_pin": "654321",
            "is_published": True,
        },
    )
    assert created.status_code == 200

    payload = {
        "full_name": "Multi Event Person",
        "email": "same@example.com",
        "organization": "Halika Org",
        "contact_number": "+63 900 000 0000",
    }

    first = test_client.post("/api/register", json=payload)
    second = test_client.post("/api/e/event-two/register", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200


def test_cross_event_checkin_is_invalid(client):
    test_client, db_path = client
    _login_admin(test_client)

    created = test_client.post(
        "/api/admin/events",
        json={
            "slug": "event-three",
            "name": "Event Three",
            "event_date": "2099-03-01",
            "venue": "Hall C",
            "checkin_pin": "999999",
            "is_published": True,
        },
    )
    assert created.status_code == 200

    reg = test_client.post(
        "/api/register",
        json={
            "full_name": "Cross Event Person",
            "email": "cross@example.com",
            "organization": "Halika Org",
            "contact_number": "+63 900 000 0001",
        },
    )
    assert reg.status_code == 200
    attendee_id = reg.json()["id"]

    conn = sqlite3.connect(db_path)
    try:
        event_id = conn.execute("SELECT event_id FROM attendees WHERE id = ?", (attendee_id,)).fetchone()[0]
    finally:
        conn.close()

    payload = make_payload(event_id, attendee_id)
    check = test_client.post(
        "/api/e/event-three/checkin",
        headers={"X-Halika-Pin": "999999"},
        json={"payload": payload},
    )
    assert check.status_code == 200
    assert check.json()["status"] == "invalid"


def test_admin_auth_required_for_events_api(client):
    test_client, _ = client

    denied = test_client.get("/api/admin/events")
    assert denied.status_code == 401

    _login_admin(test_client)
    allowed = test_client.get("/api/admin/events")
    assert allowed.status_code == 200
    assert "events" in allowed.json()

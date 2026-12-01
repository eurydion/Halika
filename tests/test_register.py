from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("EVENT_NAME", "Halika Test Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Test Hall")
    get_settings.cache_clear()

    with TestClient(app) as test_client:
        yield test_client, db_path


def test_register_happy_path(client):
    test_client, db_path = client
    payload = {
        "full_name": "  Test Person  ",
        "email": "TEST@example.com",
        "organization": " Halika Org ",
        "contact_number": "+63 900 000 0000",
    }

    response = test_client.post("/api/register", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "id" in body
    assert body["message"] == "Registration successful."

    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT full_name, email, organization, contact_number FROM attendees"
        ).fetchone()
    finally:
        conn.close()

    assert row == (
        "Test Person",
        "test@example.com",
        "Halika Org",
        "+63 900 000 0000",
    )


def test_register_missing_field_returns_422(client):
    test_client, _ = client
    payload = {
        "full_name": "Test Person",
        "email": "test@example.com",
        "contact_number": "+63 900 000 0000",
    }

    response = test_client.post("/api/register", json=payload)
    assert response.status_code == 422
    assert "organization" in response.json()["errors"]


def test_register_bad_email_returns_422(client):
    test_client, _ = client
    payload = {
        "full_name": "Test Person",
        "email": "not-an-email",
        "organization": "Halika Org",
        "contact_number": "+63 900 000 0000",
    }

    response = test_client.post("/api/register", json=payload)
    assert response.status_code == 422
    assert "email" in response.json()["errors"]


def test_register_duplicate_email_returns_409(client):
    test_client, _ = client
    payload = {
        "full_name": "Test Person",
        "email": "test@example.com",
        "organization": "Halika Org",
        "contact_number": "+63 900 000 0000",
    }

    first = test_client.post("/api/register", json=payload)
    assert first.status_code == 200

    second = test_client.post("/api/register", json=payload)
    assert second.status_code == 409
    assert second.json()["message"] == "This email is already registered for this event."

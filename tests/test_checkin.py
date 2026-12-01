from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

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
    monkeypatch.setenv("CHECKIN_PIN", "123456")
    monkeypatch.setenv("EMAIL_MODE", "console")
    monkeypatch.setenv("EMAIL_FROM", "noreply@example.com")
    monkeypatch.setenv("EMAIL_FROM_NAME", "Halika")
    monkeypatch.setenv("EVENT_NAME", "Halika Test Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Test Hall")
    get_settings.cache_clear()

    with TestClient(app) as test_client:
        yield test_client


def _register_and_payload(client: TestClient, email: str):
    response = client.post(
        "/api/register",
        json={
            "full_name": "Checkin Person",
            "email": email,
            "organization": "Halika Org",
            "contact_number": "+63 900 000 0000",
        },
    )
    assert response.status_code == 200
    attendee_id = response.json()["id"]
    return attendee_id, make_payload(attendee_id)


def test_checkin_ok_then_already(client):
    attendee_id, payload = _register_and_payload(client, "checkin-ok@example.com")

    first = client.post(
        "/api/checkin",
        headers={"X-Halika-Pin": "123456"},
        json={"payload": payload, "device": "Door 1"},
    )
    assert first.status_code == 200
    first_body = first.json()
    assert first_body["status"] == "ok"
    assert first_body["name"] == "Checkin Person"
    first_time = first_body["checked_in_at"]

    second = client.post(
        "/api/checkin",
        headers={"X-Halika-Pin": "123456"},
        json={"payload": payload, "device": "Door 2"},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["status"] == "already"
    assert second_body["checked_in_at"] == first_time


def test_checkin_forged_payload_invalid(client):
    _, payload = _register_and_payload(client, "checkin-forge@example.com")
    bad = payload[:-1] + ("0" if payload[-1] != "0" else "1")

    response = client.post(
        "/api/checkin",
        headers={"X-Halika-Pin": "123456"},
        json={"payload": bad},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "invalid"


def test_checkin_unknown_id_invalid(client):
    unknown_id = uuid4().hex
    payload = make_payload(unknown_id)

    response = client.post(
        "/api/checkin",
        headers={"X-Halika-Pin": "123456"},
        json={"payload": payload},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "invalid"


def test_checkin_wrong_pin_rejected(client):
    _, payload = _register_and_payload(client, "checkin-wrongpin@example.com")
    response = client.post(
        "/api/checkin",
        headers={"X-Halika-Pin": "000000"},
        json={"payload": payload},
    )
    assert response.status_code == 401


def test_checkin_concurrent_double_scan(client):
    _, payload = _register_and_payload(client, "checkin-race@example.com")

    def scan_once():
        with TestClient(app) as c:
            return c.post(
                "/api/checkin",
                headers={"X-Halika-Pin": "123456"},
                json={"payload": payload, "device": "Race"},
            ).json()["status"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: scan_once(), range(2)))

    assert sorted(results) == ["already", "ok"]

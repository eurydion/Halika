from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("EMAIL_MODE", "console")
    monkeypatch.setenv("EMAIL_FROM", "noreply@example.com")
    monkeypatch.setenv("ADMIN_EMAIL", "")
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    monkeypatch.setenv("EVENT_NAME", "Default Event")
    monkeypatch.setenv("EVENT_DATE", "2099-01-01")
    monkeypatch.setenv("EVENT_VENUE", "Hall A")
    monkeypatch.setenv("CHECKIN_PIN", "123456")
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client


def _signup(c: TestClient, email: str) -> None:
    r = c.post("/api/auth/signup", json={"email": email, "password": "password-123"})
    assert r.status_code == 200


def _create(c: TestClient, **extra) -> str:
    body = {
        "name": "Flow Test Night",
        "starts_at": "2099-05-01T18:30",
        "location_type": "in_person",
        "location_text": "Hall Z",
        "status": "published",
    }
    body.update(extra)
    r = c.post("/api/events", json=body)
    assert r.status_code == 200, r.json()
    assert r.json()["next"].startswith("/manage/")
    return r.json()["slug"]


def _guest(n: int) -> dict[str, str]:
    return {
        "full_name": f"Guest {n}",
        "email": f"guest{n}@example.com",
        "organization": "Org",
        "contact_number": "+63 900 000 0000",
    }


def test_registration_returns_ticket_page(client):
    _signup(client, "host@example.com")
    slug = _create(client)
    r = client.post(f"/api/e/{slug}/register", json=_guest(1))
    assert r.status_code == 200
    ticket_url = r.json()["ticket_url"]
    page = client.get(ticket_url)
    assert page.status_code == 200
    assert "Guest 1" in page.text
    assert f"/qr/{r.json()['id']}.png" in page.text


def test_capacity_is_enforced(client):
    _signup(client, "host@example.com")
    slug = _create(client, capacity=1)
    assert client.post(f"/api/e/{slug}/register", json=_guest(1)).status_code == 200
    full = client.post(f"/api/e/{slug}/register", json=_guest(2))
    assert full.status_code == 409
    assert "full" in full.json()["message"].lower()


def test_manage_data_includes_pin_and_is_owner_only(client):
    _signup(client, "host@example.com")
    slug = _create(client)
    data = client.get(f"/api/events/{slug}/manage").json()["event"]
    assert len(data["checkin_pin"]) == 6
    assert data["share_url"].endswith(f"/e/{slug}")

    client.post("/api/auth/logout")
    _signup(client, "other@example.com")
    assert client.get(f"/api/events/{slug}/manage").status_code == 403
    assert client.get(f"/api/events/{slug}/guests").status_code == 403
    assert client.get(f"/api/admin/events/{slug}/attendees").status_code == 403


def test_host_can_check_in_and_undo_from_guest_list(client):
    _signup(client, "host@example.com")
    slug = _create(client)
    attendee_id = client.post(f"/api/e/{slug}/register", json=_guest(1)).json()["id"]

    first = client.post(f"/api/events/{slug}/guests/{attendee_id}/checkin")
    assert first.json()["status"] == "ok"
    again = client.post(f"/api/events/{slug}/guests/{attendee_id}/checkin")
    assert again.json()["status"] == "already"
    undo = client.delete(f"/api/events/{slug}/guests/{attendee_id}/checkin")
    assert undo.status_code == 200

    csv_text = client.get(f"/api/events/{slug}/guests.csv").text
    assert "Guest 1" in csv_text


def test_door_staff_pin_verify_search_and_manual_checkin(client):
    _signup(client, "host@example.com")
    slug = _create(client)
    pin = client.get(f"/api/events/{slug}/manage").json()["event"]["checkin_pin"]
    attendee_id = client.post(f"/api/e/{slug}/register", json=_guest(7)).json()["id"]
    client.post("/api/auth/logout")

    assert client.post(f"/api/e/{slug}/checkin/verify", headers={"X-Halika-Pin": "000000"}).status_code == 401
    ok = client.post(f"/api/e/{slug}/checkin/verify", headers={"X-Halika-Pin": pin})
    assert ok.status_code == 200 and ok.json()["total"] == 1

    found = client.get(f"/api/e/{slug}/checkin/guests?q=guest 7", headers={"X-Halika-Pin": pin}).json()
    assert found["guests"][0]["id"] == attendee_id

    checked = client.post(
        f"/api/e/{slug}/checkin", headers={"X-Halika-Pin": pin}, json={"attendee_id": attendee_id}
    )
    assert checked.json()["status"] == "ok"


def test_draft_event_hidden_from_public(client):
    _signup(client, "host@example.com")
    slug = _create(client, status="draft")
    assert client.get(f"/e/{slug}").status_code == 200
    client.post("/api/auth/logout")
    assert client.get(f"/e/{slug}").status_code == 404
    assert client.post(f"/api/e/{slug}/register", json=_guest(1)).status_code == 404

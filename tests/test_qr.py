from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.main import app
from app.qr import make_payload, parse_payload, sign


@pytest.fixture(autouse=True)
def set_secret(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    get_settings.cache_clear()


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
        yield test_client


def test_signature_round_trip():
    event_id = "b" * 32
    attendee_id = "a" * 32
    payload = make_payload(event_id, attendee_id)
    assert payload == f"HALIKA:{event_id}:{attendee_id}.{sign(event_id, attendee_id)}"
    assert parse_payload(payload) == (event_id, attendee_id)


def test_tampered_id_fails():
    event_id = "b" * 32
    attendee_id = "a" * 32
    payload = make_payload(event_id, attendee_id)
    tampered = payload.replace("a" * 32, "b" + ("a" * 31))
    assert parse_payload(tampered) is None


def test_tampered_sig_fails():
    event_id = "b" * 32
    attendee_id = "a" * 32
    payload = make_payload(event_id, attendee_id)
    tampered = payload[:-1] + ("0" if payload[-1] != "0" else "1")
    assert parse_payload(tampered) is None


def test_wrong_prefix_fails():
    event_id = "b" * 32
    attendee_id = "a" * 32
    payload = make_payload(event_id, attendee_id).replace("HALIKA:", "OTHER:")
    assert parse_payload(payload) is None


def test_png_created_and_valid_image(client):
    response = client.post(
        "/api/register",
        json={
            "full_name": "Test Person",
            "email": "qr1@example.com",
            "organization": "Halika Org",
            "contact_number": "+63 900 000 0001",
        },
    )
    assert response.status_code == 200
    attendee_id = response.json()["id"]

    qr_path = Path("qrcodes") / f"{attendee_id}.png"
    assert qr_path.exists()

    img = Image.open(qr_path)
    img.verify()


def test_two_registrations_have_different_qrs(client):
    first = client.post(
        "/api/register",
        json={
            "full_name": "A Person",
            "email": "qr2@example.com",
            "organization": "Halika Org",
            "contact_number": "+63 900 000 0002",
        },
    )
    second = client.post(
        "/api/register",
        json={
            "full_name": "B Person",
            "email": "qr3@example.com",
            "organization": "Halika Org",
            "contact_number": "+63 900 000 0003",
        },
    )

    assert first.status_code == 200
    assert second.status_code == 200

    id1 = first.json()["id"]
    id2 = second.json()["id"]
    assert id1 != id2

    assert (Path("qrcodes") / f"{id1}.png").exists()
    assert (Path("qrcodes") / f"{id2}.png").exists()

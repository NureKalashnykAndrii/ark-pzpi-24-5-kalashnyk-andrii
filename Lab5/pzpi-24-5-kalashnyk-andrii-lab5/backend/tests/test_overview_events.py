"""Картки акваріумів (/aquariums/overview) і спільний список подій (/events)."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from tests.helpers import at, send, series


def overview(client, headers) -> list[dict]:
    response = client.get("/api/aquariums/overview", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_requires_login(client):
    assert client.get("/api/aquariums/overview").status_code == 401


def test_overview_empty(client, auth):
    assert overview(client, auth) == []


def test_overview_without_device_and_profile(client, auth):
    body = {"name": "Порожній", "volume_l": 50, "water_type": "marine"}
    client.post("/api/aquariums", json=body, headers=auth)
    card = overview(client, auth)[0]
    assert card["name"] == "Порожній" and card["qr_token"]
    assert (card["limits"], card["device"], card["readings"], card["open_events"]) == (None, None, {}, 0)
    assert card["state"] == "no_device"


def test_overview_shows_latest_readings_and_limits(client, auth, device):
    send(client, device, ("temperature", 25.0, at(0)), ("temperature", 25.5, at(10)), ("ph", 7.0, at(5)))
    card = overview(client, auth)[0]
    assert card["readings"]["temperature"]["value"] == 25.5
    assert card["readings"]["temperature"]["quality"] == "valid"
    assert set(card["readings"]) == {"temperature", "ph"}
    assert card["limits"]["temp_max"] == 27
    assert card["device"]["online"] is True and card["device"]["interval_s"] == 60
    assert card["state"] == "normal"


def test_overview_state_priority(client, auth, device):
    """Відхилення < несправність < протікання."""
    send(client, device, *series("temperature", [28, 28, 28]))
    assert overview(client, auth)[0]["state"] == "deviation"
    send(client, device, *series("ph", [-1, -1, -1]))
    assert overview(client, auth)[0]["state"] == "fault"
    send(client, device, ("leak", 1, at(40)))
    card = overview(client, auth)[0]
    assert card["state"] == "leak" and card["open_events"] == 3


def test_overview_offline_when_silent_or_revoked(client, auth, device, db):
    assert overview(client, auth)[0]["state"] == "offline"  # ще жодного разу не виходив на зв'язок
    send(client, device, ("ph", 7.0, at(0)))
    assert overview(client, auth)[0]["state"] == "normal"
    db.execute(text("UPDATE devices SET last_seen_at = :t"), {"t": datetime.now(timezone.utc) - timedelta(seconds=200)})
    db.commit()
    assert overview(client, auth)[0]["device"]["online"] is False
    send(client, device, ("ph", 7.0, at(1)))
    client.put(f"/api/devices/{device['id']}", json={"is_active": False}, headers=auth)
    assert overview(client, auth)[0]["state"] == "offline"


def test_overview_open_event_beats_offline(client, auth, device, db):
    send(client, device, ("leak", 1, at(0)))
    db.execute(text("UPDATE devices SET last_seen_at = NULL"))
    db.commit()
    assert overview(client, auth)[0]["state"] == "leak"


def test_overview_keeps_owners_apart(client, auth, other_auth, device):
    send(client, device, ("leak", 1, at(0)))
    client.post("/api/aquariums", json={"name": "Чужий", "volume_l": 10, "water_type": "fresh"}, headers=other_auth)
    cards = overview(client, other_auth)
    assert [(c["name"], c["readings"], c["open_events"]) for c in cards] == [("Чужий", {}, 0)]


@pytest.fixture
def two_events(client, auth, device) -> dict:
    """Дві події на різних акваріумах: протікання (раніше) і відхилення температури (пізніше)."""
    second = client.post("/api/aquariums", json={"name": "Другий", "volume_l": 60, "water_type": "fresh"}, headers=auth).json()
    second_device = client.post("/api/devices", json={"aquarium_id": second["id"], "name": "ESP32-2"}, headers=auth).json()
    send(client, second_device, ("leak", 1, at(0)))
    send(client, device, *series("temperature", [28, 28, 28]))
    return second


def test_events_of_all_aquariums(client, auth, two_events):
    events = client.get("/api/events", headers=auth).json()
    assert [(e["type"], e["aquarium_name"]) for e in events] == [("out_of_range", "Прісний"), ("leak", "Другий")]
    assert events[1]["aquarium_id"] == two_events["id"]
    assert events[0]["metric"] == "temperature" and events[0]["last_notified_at"]


def test_events_status_filter_and_paging(client, auth, two_events):
    newest = client.get("/api/events?limit=1", headers=auth).json()
    assert [e["type"] for e in newest] == ["out_of_range"]
    assert [e["type"] for e in client.get("/api/events?limit=1&offset=1", headers=auth).json()] == ["leak"]
    client.post(f"/api/events/{newest[0]['id']}/acknowledge", headers=auth)
    assert [e["type"] for e in client.get("/api/events?status=active", headers=auth).json()] == ["leak"]
    assert [e["id"] for e in client.get("/api/events?status=acknowledged", headers=auth).json()] == [newest[0]["id"]]
    assert client.get("/api/events?status=unknown", headers=auth).status_code == 422


def test_events_hide_foreign(client, other_auth, two_events):
    assert client.get("/api/events", headers=other_auth).json() == []
    assert client.get("/api/events").status_code == 401

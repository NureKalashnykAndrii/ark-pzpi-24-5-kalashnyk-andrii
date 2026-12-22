"""Тести журналу обслуговування і читання подій."""
from datetime import datetime, timezone

from sqlalchemy import select

from app.models import Event, Measurement

RECORD = {"type": "water_change", "performed_at": "2026-12-04T18:00:00Z", "note": "Підміна 25%"}


def test_maintenance_crud(client, auth, aquarium, other_auth):
    """Створення, список, зміна, фото і видалення запису журналу; чужий запис — 404."""
    created = client.post(f"/api/aquariums/{aquarium['id']}/maintenance", json=RECORD, headers=auth)
    assert created.status_code == 201
    record_id = created.json()["id"]
    assert len(client.get(f"/api/aquariums/{aquarium['id']}/maintenance", headers=auth).json()) == 1
    updated = client.put(f"/api/maintenance/{record_id}", json={**RECORD, "type": "filter_cleaning"}, headers=auth)
    assert updated.json()["type"] == "filter_cleaning"
    files = {"file": ("p.png", b"\x89PNG fake", "image/png")}
    photo = client.post(f"/api/maintenance/{record_id}/photo", files=files, headers=auth)
    assert photo.json()["photo_path"].startswith("maintenance/")
    assert client.get(f"/api/maintenance/{record_id}", headers=other_auth).status_code == 404
    assert client.delete(f"/api/maintenance/{record_id}", headers=auth).status_code == 204
    assert client.get(f"/api/maintenance/{record_id}", headers=auth).status_code == 404


def test_maintenance_validation(client, auth, aquarium):
    """Невідомий тип запису — 422."""
    bad = {**RECORD, "type": "feeding"}
    assert client.post(f"/api/aquariums/{aquarium['id']}/maintenance", json=bad, headers=auth).status_code == 422


def test_events_status_computed_from_dates(client, auth, aquarium, device, db):
    """Статус події обчислюється з дат; фільтр ?status= працює за обчисленим статусом."""
    body = {"readings": [{"metric": "temperature", "value": 29.5, "measured_at": "2026-12-05T10:00:00Z"}]}
    client.post("/api/device/measurements", json=body, headers={"X-Device-Key": device["api_key"]})
    measurement = db.scalar(select(Measurement))
    now = datetime.now(timezone.utc)
    db.add_all([
        Event(measurement_id=measurement.id, type="out_of_range"),
        Event(measurement_id=measurement.id, type="out_of_range", acknowledged_at=now),
        Event(measurement_id=measurement.id, type="out_of_range", acknowledged_at=now, resolved_at=now),
    ])
    db.commit()
    url = f"/api/aquariums/{aquarium['id']}/events"
    events = client.get(url, headers=auth).json()
    assert len(events) == 3
    assert events[0]["metric"] == "temperature" and events[0]["value"] == 29.5
    assert sorted(e["status"] for e in events) == ["acknowledged", "active", "resolved"]
    for status in ("active", "acknowledged", "resolved"):
        filtered = client.get(url, params={"status": status}, headers=auth).json()
        assert [e["status"] for e in filtered] == [status]
    assert client.get(url, params={"status": "weird"}, headers=auth).status_code == 422


def test_health(client):
    """Сервер і БД доступні."""
    assert client.get("/api/health").json() == {"status": "ok", "database": "ok"}

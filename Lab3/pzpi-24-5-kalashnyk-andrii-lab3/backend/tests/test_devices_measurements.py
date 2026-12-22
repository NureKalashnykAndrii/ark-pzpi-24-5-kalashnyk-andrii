"""Тести вузлів, протоколу пристрою, показань і калібрувань."""
import hashlib
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Device


def key_header(device: dict) -> dict:
    """Заголовок автентифікації вузла."""
    return {"X-Device-Key": device["api_key"]}


def readings(*items: tuple[str, float, str]) -> dict:
    """Формує тіло запиту з показаннями (metric, value, measured_at)."""
    return {"firmware_version": "1.2.3", "readings": [{"metric": m, "value": v, "measured_at": t} for m, v, t in items]}


def test_device_key_shown_once_and_hashed(client, auth, device, db):
    """Ключ є лише у відповіді на створення; у БД — його SHA-256."""
    stored = db.scalar(select(Device))
    assert stored.api_key_hash == hashlib.sha256(device["api_key"].encode()).hexdigest()
    again = client.get(f"/api/devices/{device['id']}", headers=auth).json()
    assert "api_key" not in again


def test_one_device_per_aquarium(client, auth, aquarium, device):
    """Другий вузол на той самий акваріум — 409."""
    response = client.post("/api/devices", json={"aquarium_id": aquarium["id"], "name": "Другий"}, headers=auth)
    assert response.status_code == 409


def test_device_crud_and_foreign(client, auth, device, other_auth):
    """Зміна вузла, перевірка меж interval_s, чужий вузол — 404."""
    updated = client.put(f"/api/devices/{device['id']}", json={"interval_s": 30, "name": "Новий"}, headers=auth)
    assert updated.json()["interval_s"] == 30
    assert client.put(f"/api/devices/{device['id']}", json={"interval_s": 5}, headers=auth).status_code == 422
    assert client.get(f"/api/devices/{device['id']}", headers=other_auth).status_code == 404
    assert client.get("/api/devices", headers=other_auth).json() == []
    assert client.delete(f"/api/devices/{device['id']}", headers=auth).status_code == 204


def test_measurements_accepted_and_duplicates(client, device, db):
    """Повторне надсилання того ж пакета не створює дублікатів; оновлюються last_seen_at і прошивка."""
    body = readings(("temperature", 25.4, "2026-12-05T10:00:00Z"), ("ph", 7.1, "2026-12-05T10:00:00Z"))
    first = client.post("/api/device/measurements", json=body, headers=key_header(device))
    assert first.json() == {"accepted": 2, "duplicates": 0, "events_created": 0}
    second = client.post("/api/device/measurements", json=body, headers=key_header(device))
    assert second.json() == {"accepted": 0, "duplicates": 2, "events_created": 0}
    stored = db.scalar(select(Device))
    assert stored.firmware_version == "1.2.3" and stored.last_seen_at is not None


@pytest.mark.parametrize("headers", [{}, {"X-Device-Key": "wrong"}])
def test_measurements_bad_key(client, device, headers):
    """Без ключа — 422 (немає обов'язкового заголовка), з невірним ключем — 401."""
    body = readings(("level", 95, "2026-12-05T10:00:00Z"))
    expected = 422 if not headers else 401
    assert client.post("/api/device/measurements", json=body, headers=headers).status_code == expected


def test_inactive_device_rejected(client, auth, device):
    """Неактивний вузол не може надсилати дані — 401."""
    client.put(f"/api/devices/{device['id']}", json={"is_active": False}, headers=auth)
    body = readings(("level", 95, "2026-12-05T10:00:00Z"))
    assert client.post("/api/device/measurements", json=body, headers=key_header(device)).status_code == 401


def test_measurements_validation(client, device):
    """Невідомий параметр, leak не 0/1, час без поясу, порожній пакет — 422."""
    h = key_header(device)
    assert client.post("/api/device/measurements", json=readings(("co2", 1, "2026-12-05T10:00:00Z")), headers=h).status_code == 422
    assert client.post("/api/device/measurements", json=readings(("leak", 0.5, "2026-12-05T10:00:00Z")), headers=h).status_code == 422
    assert client.post("/api/device/measurements", json=readings(("ph", 7, "2026-12-05T10:00:00")), headers=h).status_code == 422
    assert client.post("/api/device/measurements", json={"readings": []}, headers=h).status_code == 422


def test_measurement_filters(client, auth, aquarium, device, other_auth):
    """Фільтри metric/from/to і limit; результат за зростанням часу."""
    items = [("temperature", 20 + i, f"2026-12-05T1{i}:00:00Z") for i in range(5)]
    items.append(("ph", 7, "2026-12-05T10:00:00Z"))
    client.post("/api/device/measurements", json=readings(*items), headers=key_header(device))
    url = f"/api/aquariums/{aquarium['id']}/measurements"
    temps = client.get(url, params={"metric": "temperature"}, headers=auth).json()
    assert [m["value"] for m in temps] == [20, 21, 22, 23, 24]
    ranged = client.get(url, params={"metric": "temperature", "from": "2026-12-05T11:00:00Z", "to": "2026-12-05T13:00:00Z"}, headers=auth).json()
    assert [m["value"] for m in ranged] == [21, 22, 23]
    last_two = client.get(url, params={"metric": "temperature", "limit": 2}, headers=auth).json()
    assert [m["value"] for m in last_two] == [23, 24]
    assert len(client.get(url, headers=auth).json()) == 6
    assert client.get(url, headers=other_auth).status_code == 404
    assert client.get(url, params={"limit": 6000}, headers=auth).status_code == 422


def test_latest_readings(client, auth, device):
    """Останнє значення за кожним параметром."""
    body = {"readings": [
        {"metric": "ph", "value": 7.0, "raw_value": 7.2, "measured_at": "2026-12-05T10:00:00Z"},
        {"metric": "ph", "value": 7.1, "raw_value": 7.3, "measured_at": "2026-12-05T11:00:00Z"},
        {"metric": "level", "value": 95, "measured_at": "2026-12-05T10:30:00Z"},
    ]}
    client.post("/api/device/measurements", json=body, headers=key_header(device))
    latest = {r["metric"]: r for r in client.get(f"/api/devices/{device['id']}/latest", headers=auth).json()}
    assert latest["ph"]["value"] == 7.1 and latest["ph"]["raw_value"] == 7.3
    assert latest["level"]["value"] == 95


def test_two_point_calibration_math(client, auth, device):
    """Двоточкове калібрування: slope = (ref2-ref1)/(raw2-raw1), offset = ref1 - slope*raw1."""
    body = {"metric": "ph", "ref1": 7.0, "raw1": 2.5, "ref2": 4.0, "raw2": 3.0}
    response = client.post(f"/api/devices/{device['id']}/calibrations", json=body, headers=auth)
    assert response.status_code == 201
    cal = response.json()
    assert cal["slope"] == pytest.approx(-6.0)
    assert cal["offset"] == pytest.approx(22.0)
    # Наступне калібрування — через calibration_interval_days (30 днів) із system_settings
    performed = datetime.fromisoformat(cal["performed_at"].replace("Z", "+00:00"))
    due = datetime.fromisoformat(cal["next_due_at"].replace("Z", "+00:00"))
    assert due - performed == timedelta(days=30)


def test_one_point_calibration_and_config(client, auth, device, profile):
    """Одна точка: slope = 1, offset = ref1 - raw1; конфігурація вузла бере останнє калібрування і межі профілю."""
    url = f"/api/devices/{device['id']}/calibrations"
    one = client.post(url, json={"metric": "temperature", "ref1": 25.0, "raw1": 24.7}, headers=auth).json()
    assert one["slope"] == 1 and one["offset"] == pytest.approx(0.3)
    config = client.get("/api/device/config", headers=key_header(device)).json()
    assert config["interval_s"] == 60
    assert config["limits"]["temp_max"] == profile["temp_max"]
    assert config["calibrations"]["temperature"]["offset"] == pytest.approx(0.3)
    assert config["calibrations"]["ph"] is None
    assert len(client.get(url, headers=auth).json()) == 1
    assert client.delete(f"/api/calibrations/{one['id']}", headers=auth).status_code == 204
    assert client.get(url, headers=auth).json() == []


def test_calibration_validation_and_foreign(client, auth, device, other_auth):
    """Неповна друга точка, однакові raw, невідомий параметр — 422; чужий вузол — 404."""
    url = f"/api/devices/{device['id']}/calibrations"
    assert client.post(url, json={"metric": "ph", "ref1": 7, "raw1": 2.5, "ref2": 4}, headers=auth).status_code == 422
    assert client.post(url, json={"metric": "ph", "ref1": 7, "raw1": 2.5, "ref2": 4, "raw2": 2.5}, headers=auth).status_code == 422
    assert client.post(url, json={"metric": "level", "ref1": 7, "raw1": 2.5}, headers=auth).status_code == 422
    assert client.post(url, json={"metric": "ph", "ref1": 7, "raw1": 2.5}, headers=other_auth).status_code == 404

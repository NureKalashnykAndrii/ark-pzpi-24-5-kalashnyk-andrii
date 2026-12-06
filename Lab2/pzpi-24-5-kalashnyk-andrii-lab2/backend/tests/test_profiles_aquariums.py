"""Тести CRUD профілів меж і акваріумів, перевірки власника та каскадного видалення."""
from sqlalchemy import func, select

from app.models import Aquarium, Device, Measurement
from tests.conftest import PROFILE


def test_profile_crud(client, auth, profile):
    """Створення, читання, зміна і видалення профілю."""
    assert client.get("/api/profiles", headers=auth).json()[0]["name"] == "Тропічний"
    updated = client.put(f"/api/profiles/{profile['id']}", json={**PROFILE, "temp_max": 28}, headers=auth)
    assert updated.status_code == 200 and updated.json()["temp_max"] == 28
    assert client.delete(f"/api/profiles/{profile['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/profiles/{profile['id']}", headers=auth).status_code == 404


def test_profile_invalid_ranges_and_duplicate_name(client, auth, profile):
    """Неправильні межі — 422, повторна назва — 409."""
    assert client.post("/api/profiles", json={**PROFILE, "name": "X", "temp_min": 30}, headers=auth).status_code == 422
    assert client.post("/api/profiles", json={**PROFILE, "name": "X", "ph_max": 15}, headers=auth).status_code == 422
    assert client.post("/api/profiles", json={**PROFILE, "name": "X", "level_min": 100}, headers=auth).status_code == 422
    assert client.post("/api/profiles", json=PROFILE, headers=auth).status_code == 409


def test_foreign_profile_is_404(client, profile, other_auth):
    """Чужий профіль недоступний — 404, а не 403."""
    assert client.get(f"/api/profiles/{profile['id']}", headers=other_auth).status_code == 404
    assert client.put(f"/api/profiles/{profile['id']}", json=PROFILE, headers=other_auth).status_code == 404
    assert client.delete(f"/api/profiles/{profile['id']}", headers=other_auth).status_code == 404
    assert client.get("/api/profiles", headers=other_auth).json() == []


def test_aquarium_crud_and_qr(client, auth, aquarium, profile):
    """Акваріум отримує qr_token; деталі містять профіль; PUT змінює лише передані поля."""
    assert len(aquarium["qr_token"]) == 32
    detail = client.get(f"/api/aquariums/{aquarium['id']}", headers=auth).json()
    assert detail["profile"]["id"] == profile["id"] and detail["device"] is None
    by_qr = client.get(f"/api/aquariums/by-qr/{aquarium['qr_token']}", headers=auth)
    assert by_qr.status_code == 200 and by_qr.json()["id"] == aquarium["id"]
    updated = client.put(f"/api/aquariums/{aquarium['id']}", json={"name": "Новий", "profile_id": None}, headers=auth)
    assert updated.json()["name"] == "Новий" and updated.json()["profile"] is None
    assert updated.json()["volume_l"] == 120
    assert client.post("/api/aquariums", json={"name": "Z", "volume_l": 0, "water_type": "fresh"}, headers=auth).status_code == 422
    assert client.post("/api/aquariums", json={"name": "Z", "volume_l": 10, "water_type": "salty"}, headers=auth).status_code == 422


def test_aquarium_foreign_access_and_foreign_profile(client, aquarium, profile, other_auth):
    """Чужий акваріум і QR — 404; чужий профіль не можна призначити своєму акваріуму."""
    assert client.get(f"/api/aquariums/{aquarium['id']}", headers=other_auth).status_code == 404
    assert client.get(f"/api/aquariums/by-qr/{aquarium['qr_token']}", headers=other_auth).status_code == 404
    body = {"name": "Мій", "volume_l": 50, "water_type": "fresh", "profile_id": profile["id"]}
    assert client.post("/api/aquariums", json=body, headers=other_auth).status_code == 404


def test_delete_profile_sets_null_in_aquarium(client, auth, aquarium, profile):
    """Видалення профілю не видаляє акваріум, а знімає з нього профіль (SET NULL)."""
    client.delete(f"/api/profiles/{profile['id']}", headers=auth)
    assert client.get(f"/api/aquariums/{aquarium['id']}", headers=auth).json()["profile_id"] is None


def test_delete_aquarium_cascades(client, auth, aquarium, device, db):
    """Видалення акваріума каскадно видаляє вузол і показання."""
    reading = {"metric": "temperature", "value": 25, "measured_at": "2026-12-05T10:00:00Z"}
    client.post("/api/device/measurements", json={"readings": [reading]}, headers={"X-Device-Key": device["api_key"]})
    assert db.scalar(select(func.count()).select_from(Measurement)) == 1
    assert client.delete(f"/api/aquariums/{aquarium['id']}", headers=auth).status_code == 204
    assert db.scalar(select(func.count()).select_from(Aquarium)) == 0
    assert db.scalar(select(func.count()).select_from(Device)) == 0
    assert db.scalar(select(func.count()).select_from(Measurement)) == 0


def test_aquarium_photo_upload(client, auth, aquarium):
    """Фото JPEG зберігається і доступне за /media; інший тип файла — 415."""
    files = {"file": ("a.jpg", b"\xff\xd8\xff fake jpeg", "image/jpeg")}
    response = client.post(f"/api/aquariums/{aquarium['id']}/photo", files=files, headers=auth)
    assert response.status_code == 200
    path = response.json()["photo_path"]
    assert path.startswith("aquariums/")
    bad = {"file": ("a.txt", b"text", "text/plain")}
    assert client.post(f"/api/aquariums/{aquarium['id']}/photo", files=bad, headers=auth).status_code == 415

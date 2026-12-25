"""Файли фото зникають разом із даними, яких вони стосуються."""
import pytest

from app.config import settings
from app.media import delete_photos

PHOTO = {"file": ("p.png", b"\x89PNG fake", "image/png")}
RECORD = {"type": "water_change", "performed_at": "2026-12-05T10:00:00Z", "note": ""}


def stored() -> list[str]:
    """Файли у папці фото, шляхи відносно неї."""
    root = settings.media_path
    return sorted(file.relative_to(root).as_posix() for file in root.rglob("*.png"))


def upload(client, headers, address: str) -> str:
    response = client.post(f"/api/{address}/photo", files=PHOTO, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["photo_path"]


@pytest.fixture
def photos(client, auth, aquarium) -> dict:
    """Акваріум із фото і запис обслуговування з фото."""
    record = client.post(f"/api/aquariums/{aquarium['id']}/maintenance", json=RECORD, headers=auth).json()
    paths = {
        "record_id": record["id"],
        "aquarium": upload(client, auth, f"aquariums/{aquarium['id']}"),
        "record": upload(client, auth, f"maintenance/{record['id']}"),
    }
    assert stored() == sorted([paths["aquarium"], paths["record"]])
    return paths


def test_new_photo_replaces_old_file(client, auth, aquarium, photos):
    new = upload(client, auth, f"aquariums/{aquarium['id']}")
    assert stored() == sorted([new, photos["record"]])


def test_deleting_record_removes_only_its_photo(client, auth, photos):
    assert client.delete(f"/api/maintenance/{photos['record_id']}", headers=auth).status_code == 204
    assert stored() == [photos["aquarium"]]


def test_deleting_aquarium_removes_all_its_photos(client, auth, aquarium, photos):
    assert client.delete(f"/api/aquariums/{aquarium['id']}", headers=auth).status_code == 204
    assert stored() == []


def test_deleting_account_keeps_photos_of_others(client, auth, other_auth, photos):
    body = {"name": "Чужий", "volume_l": 50, "water_type": "fresh"}
    other = client.post("/api/aquariums", json=body, headers=other_auth).json()
    kept = upload(client, other_auth, f"aquariums/{other['id']}")
    assert client.delete("/api/users/me", headers=auth).status_code == 204
    assert stored() == [kept]


def test_missing_and_outside_files_are_safe(tmp_path, monkeypatch):
    """Відсутній файл - не помилка, а файл поза папкою фото не чіпається."""
    monkeypatch.setattr(settings, "media_dir", str(tmp_path / "media"))
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    delete_photos([None, "aquariums/none.png", "../secret.txt", str(outside)])
    assert outside.exists()

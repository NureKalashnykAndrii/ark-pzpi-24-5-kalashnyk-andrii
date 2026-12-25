"""Тести адміністративного API."""
import gzip
import json

import pytest
from sqlalchemy import select

from app.models import AuditLog
from app.services import tls
from tests.conftest import register_and_login
from tests.helpers import at, send


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", "/api/admin/users"), ("get", "/api/admin/stats"), ("get", "/api/admin/settings"),
     ("post", "/api/admin/backups"), ("get", "/api/admin/audit-log"), ("post", "/api/admin/jobs/rollup/run")],
)
def test_regular_user_gets_403(client, auth, method, path):
    """Звичайний користувач - 403, без токена - 401."""
    assert getattr(client, method)(path, headers=auth).status_code == 403
    assert getattr(client, method)(path).status_code == 401


def test_users_search_block_and_unblock(client, admin_auth, auth):
    """Пошук, блокування (вхід і чинний токен перестають працювати), розблокування."""
    users = client.get("/api/admin/users", params={"q": "OWNER"}, headers=admin_auth).json()
    assert [u["email"] for u in users] == ["owner@example.com"]
    assert [u["email"] for u in client.get("/api/admin/users", params={"role": "admin"}, headers=admin_auth).json()] == ["admin@example.com"]
    user_id = users[0]["id"]

    blocked = client.patch(f"/api/admin/users/{user_id}", json={"is_active": False}, headers=admin_auth)
    assert blocked.json()["is_active"] is False
    assert client.get("/api/users/me", headers=auth).status_code == 401
    assert client.post("/api/auth/login", data={"username": "owner@example.com", "password": "Password1"}).status_code == 401
    assert client.get("/api/admin/users", params={"is_active": False}, headers=admin_auth).json()[0]["id"] == user_id

    client.patch(f"/api/admin/users/{user_id}", json={"is_active": True, "role": "admin"}, headers=admin_auth)
    assert client.get("/api/admin/stats", headers=auth).status_code == 200
    assert client.patch("/api/admin/users/999999", json={"is_active": False}, headers=admin_auth).status_code == 404


def test_admin_cannot_block_or_demote_self(client, admin_auth):
    """Заблокувати себе чи зняти з себе роль admin - 409."""
    me = client.get("/api/users/me", headers=admin_auth).json()
    assert client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin_auth).status_code == 409
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "user"}, headers=admin_auth).status_code == 409


def test_settings_validation_and_audit(client, admin_auth, db):
    """Невідомий ключ - 404, значення поза межами - 422; зміна фіксує updated_by і запис settings.update."""
    items = {s["key"]: s for s in client.get("/api/admin/settings", headers=admin_auth).json()}
    assert items["rule_consecutive"]["value"] == 3 and items["rule_consecutive"]["description"]
    assert client.put("/api/admin/settings/unknown", json={"value": 1}, headers=admin_auth).status_code == 404
    assert client.put("/api/admin/settings/rule_consecutive", json={"value": 0}, headers=admin_auth).status_code == 422
    assert client.put("/api/admin/settings/rule_consecutive", json={"value": "abc"}, headers=admin_auth).status_code == 422
    updated = client.put("/api/admin/settings/rule_consecutive", json={"value": 5}, headers=admin_auth).json()
    assert updated["value"] == 5 and updated["updated_by_email"] == "admin@example.com"
    assert db.scalar(select(AuditLog.details).where(AuditLog.action == "settings.update")) == '{"key": "rule_consecutive", "value": 5}'


def test_setting_changes_business_rule(client, admin_auth, device):
    """rule_consecutive = 1 - подія вже з першого показання поза межами."""
    client.put("/api/admin/settings/rule_consecutive", json={"value": 1}, headers=admin_auth)
    assert send(client, device, ("temperature", 30.0, at(0)))["events_created"] == 1


def test_audit_log_filters(client, admin_auth, auth):
    """Фільтр за префіксом дії і користувачем; найновіші спочатку; пагінація."""
    client.post("/api/auth/login", data={"username": "owner@example.com", "password": "bad-password"})
    url = "/api/admin/audit-log"
    failed = client.get(url, params={"action": "auth.login_failed"}, headers=admin_auth).json()
    assert len(failed) == 1 and "owner@example.com" in failed[0]["details"]
    logins = client.get(url, params={"action": "auth."}, headers=admin_auth).json()
    assert logins[0]["action"] == "auth.login_failed"  # найновіший
    owner_id = client.get("/api/users/me", headers=auth).json()["id"]
    own = client.get(url, params={"user_id": owner_id}, headers=admin_auth).json()
    assert {e["user_email"] for e in own} == {"owner@example.com"}
    assert len(client.get(url, params={"limit": 2}, headers=admin_auth).json()) == 2
    assert client.get(url, params={"from": "2100-01-01T00:00:00Z"}, headers=admin_auth).json() == []


def test_stats_and_devices(client, admin_auth, device):
    """Статистика і список вузлів з online."""
    send(client, device, ("leak", 1, at(0)))
    stats = client.get("/api/admin/stats", headers=admin_auth).json()
    assert stats["users_total"] == 2 and stats["aquariums"] == 1
    assert stats["devices_online"] == 1 and stats["open_events"]["leak"] == 1
    assert stats["measurements_24h"] == 1 and stats["llm_calls_today"] == 0
    devices = client.get("/api/admin/devices", headers=admin_auth).json()
    assert devices[0]["owner_email"] == "owner@example.com" and devices[0]["online"] is True


def test_revoke_and_rotate_key(client, admin_auth, device):
    """Відкликаний ключ - 401; після rotate-key старий ключ - 401, новий працює."""
    old = {"X-Device-Key": device["api_key"]}
    assert client.post(f"/api/admin/devices/{device['id']}/revoke", headers=admin_auth).json()["is_active"] is False
    assert client.get("/api/device/config", headers=old).status_code == 401
    rotated = client.post(f"/api/admin/devices/{device['id']}/rotate-key", headers=admin_auth).json()
    assert rotated["is_active"] is True and rotated["api_key"] != device["api_key"]
    assert client.get("/api/device/config", headers=old).status_code == 401
    assert client.get("/api/device/config", headers={"X-Device-Key": rotated["api_key"]}).status_code == 200
    assert client.post("/api/admin/devices/999999/revoke", headers=admin_auth).status_code == 404


def test_backup_and_restore(client, admin_auth, auth, aquarium, device):
    """Копія → зміни → відновлення повертає дані; файл можна скачати, завантажити і видалити."""
    send(client, device, ("ph", 7.0, at(0)))
    created = client.post("/api/admin/backups", headers=admin_auth)
    assert created.status_code == 201
    name = created.json()["name"]
    assert name.startswith("aquastar-") and name.endswith(".json.gz")

    client.delete(f"/api/aquariums/{aquarium['id']}", headers=auth)
    assert client.get("/api/aquariums", headers=auth).json() == []

    restored = client.post(f"/api/admin/backups/{name}/restore", headers=admin_auth)
    assert restored.status_code == 200 and restored.json()["restored_rows"]["measurements"] == 1
    assert [a["id"] for a in client.get("/api/aquariums", headers=auth).json()] == [aquarium["id"]]
    # послідовності після відновлення продовжують нумерацію
    new = client.post("/api/aquariums", json={"name": "Новий", "volume_l": 50, "water_type": "fresh"}, headers=auth)
    assert new.status_code == 201 and new.json()["id"] > aquarium["id"]

    raw = client.get(f"/api/admin/backups/{name}", headers=admin_auth).content
    assert json.loads(gzip.decompress(raw))["format"] == "aquastar-backup"
    uploaded = client.post("/api/admin/backups/upload", files={"file": ("copy.json.gz", raw, "application/gzip")}, headers=admin_auth)
    assert uploaded.status_code == 201 and uploaded.json()["name"] == "copy.json.gz"
    bad = client.post("/api/admin/backups/upload", files={"file": ("x.json.gz", b"not gzip", "application/gzip")}, headers=admin_auth)
    assert bad.status_code == 422
    assert {b["name"] for b in client.get("/api/admin/backups", headers=admin_auth).json()} == {name, "copy.json.gz"}
    assert client.delete("/api/admin/backups/copy.json.gz", headers=admin_auth).status_code == 204
    assert client.get("/api/admin/backups/..%2F.env", headers=admin_auth).status_code in (404, 422)
    assert client.post("/api/admin/backups/missing.json.gz/restore", headers=admin_auth).status_code == 404


def test_backup_keep_limit(client, admin_auth, db):
    """Зберігаються лише backup_keep останніх копій."""
    from datetime import datetime, timedelta, timezone

    from app.services import backup

    client.put("/api/admin/settings/backup_keep", json={"value": 2}, headers=admin_auth)
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for i in range(3):
        backup.create(db, start + timedelta(minutes=i))
    assert len(backup.list_backups()) == 2


def test_export_table(client, admin_auth, aquarium):
    """Експорт таблиці у JSON і CSV; недозволена таблиця - 422."""
    as_json = client.get("/api/admin/export", params={"table": "aquariums"}, headers=admin_auth)
    assert as_json.json()[0]["name"] == "Прісний"
    as_csv = client.get("/api/admin/export", params={"table": "system_settings", "format": "csv"}, headers=admin_auth)
    assert as_csv.headers["content-type"].startswith("text/csv") and "rule_consecutive" in as_csv.text
    assert client.get("/api/admin/export", params={"table": "users"}, headers=admin_auth).status_code == 422


def test_tls_info_and_upload(client, admin_auth):
    """Немає сертифіката - 404; завантаження пари - інформація з warning=false; чужий ключ - 422."""
    assert client.get("/api/admin/tls", headers=admin_auth).status_code == 404
    cert, key = tls.generate_self_signed(days=365)
    _, other_key = tls.generate_self_signed(days=365)
    files = {"cert": ("server.crt", cert), "key": ("server.key", key)}
    uploaded = client.post("/api/admin/tls", files=files, headers=admin_auth)
    assert uploaded.status_code == 200
    info = client.get("/api/admin/tls", headers=admin_auth).json()
    assert "CN=localhost" in info["subject"] and info["self_signed"] is True
    assert 363 <= info["days_left"] <= 365 and info["warning"] is False
    mismatch = client.post("/api/admin/tls", files={"cert": ("c", cert), "key": ("k", other_key)}, headers=admin_auth)
    assert mismatch.status_code == 422


def test_tls_warning_when_expiring(client, admin_auth):
    """Сертифікат на 10 днів - warning=true."""
    cert, key = tls.generate_self_signed(days=10)
    client.post("/api/admin/tls", files={"cert": ("c", cert), "key": ("k", key)}, headers=admin_auth)
    assert client.get("/api/admin/tls", headers=admin_auth).json()["warning"] is True


def test_run_jobs(client, admin_auth, db):
    """Ручний запуск кожної фонової задачі; невідома задача - 404; запуск записано в журнал."""
    for name in ("notify", "rollup", "llm", "retention", "backup"):
        response = client.post(f"/api/admin/jobs/{name}/run", headers=admin_auth)
        assert response.status_code == 200, response.text
        assert response.json()["job"] == name
    assert client.post("/api/admin/jobs/unknown/run", headers=admin_auth).status_code == 404
    assert len(list(db.scalars(select(AuditLog).where(AuditLog.action == "job.run")))) == 5


def test_blocked_admin_action_logged(client, admin_auth):
    """Дії адміністратора потрапляють у журнал."""
    other = register_and_login(client, "x@example.com")
    user_id = client.get("/api/users/me", headers=other).json()["id"]
    client.patch(f"/api/admin/users/{user_id}", json={"is_active": False}, headers=admin_auth)
    entries = client.get("/api/admin/audit-log", params={"action": "admin."}, headers=admin_auth).json()
    assert entries[0]["action"] == "admin.user_update" and '"is_active": [true, false]' in entries[0]["details"]

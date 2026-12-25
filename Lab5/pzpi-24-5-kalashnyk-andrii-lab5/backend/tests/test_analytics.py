"""Тести агрегатів, порівняння «до/після», текстових підсумків, калібрувань, очищення і копії даних."""
from datetime import datetime, timedelta, timezone

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.main import app
from app.models import AuditLog, MaintenanceRecord, Measurement, MeasurementAggregate
from app.services import aggregates, llm, retention
from tests.helpers import send


def iso(dt: datetime) -> str:
    return dt.isoformat()


def test_aggregates_hour_and_day_with_timezone(client, auth, aquarium, device, db):
    """Година - за UTC; доба - за поясом власника (Europe/Kyiv, UTC+2 узимку). invalid не враховується."""
    # 21:30 і 22:30 UTC 1 грудня - це 23:30 1 грудня і 00:30 2 грудня за Києвом
    t1 = datetime(2026, 12, 1, 21, 30, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 1, 22, 30, tzinfo=timezone.utc)
    send(client, device, ("temperature", 25.0, iso(t1)), ("temperature", 26.0, iso(t1 + timedelta(minutes=20))),
         ("temperature", -127, iso(t1 + timedelta(minutes=25))), ("temperature", 26.4, iso(t2)))
    aggregates.recompute(db, t1, t2 + timedelta(hours=1))
    db.commit()

    url = f"/api/aquariums/{aquarium['id']}/aggregates"
    hours = client.get(url, params={"metric": "temperature", "period": "hour"}, headers=auth).json()
    assert [(h["bucket_start"][:16], h["min_value"], h["max_value"], h["avg_value"], h["count"]) for h in hours] == [
        ("2026-12-01T21:00", 25.0, 26.0, 25.5, 2),
        ("2026-12-01T22:00", 26.4, 26.4, 26.4, 1),
    ]
    days = client.get(url, params={"metric": "temperature", "period": "day"}, headers=auth).json()
    # Початок доби за Києвом у UTC: 22:00 попереднього дня
    assert [(d["bucket_start"][:16], d["count"]) for d in days] == [("2026-11-30T22:00", 2), ("2026-12-01T22:00", 1)]

    # Повторний перерахунок (upsert) не дублює агрегати
    aggregates.recompute(db, t1, t2 + timedelta(hours=1))
    db.commit()
    assert db.scalar(select(text("count(*)")).select_from(MeasurementAggregate)) == 4


def test_rollup_job_covers_last_48h(client, auth, aquarium, device, db):
    """Задача rollup рахує свіжі показання (зокрема пізні пакети з буфера)."""
    now = datetime.now(timezone.utc)
    send(client, device, ("ph", 7.0, iso(now - timedelta(hours=30))), ("ph", 7.2, iso(now - timedelta(minutes=5))))
    aggregates.rollup(db, now)
    rows = client.get(f"/api/aquariums/{aquarium['id']}/aggregates", params={"metric": "ph"}, headers=auth).json()
    assert len(rows) == 2


def make_record(client, auth, aquarium, performed_at: datetime) -> int:
    body = {"type": "water_change", "performed_at": iso(performed_at), "note": "Приватна примітка Андрія"}
    response = client.post(f"/api/aquariums/{aquarium['id']}/maintenance", json=body, headers=auth)
    assert response.status_code == 201
    return response.json()["id"]


def test_comparison_before_after(client, auth, aquarium, device):
    """Вікна [t−24h; t) і (t; t+24h]; delta_avg; немає даних - null; complete за часом."""
    t = datetime.now(timezone.utc) - timedelta(hours=30)
    send(client, device, ("temperature", 25.0, iso(t - timedelta(hours=2))), ("temperature", 25.4, iso(t - timedelta(hours=1))),
         ("temperature", 24.0, iso(t + timedelta(hours=1))), ("temperature", 24.6, iso(t + timedelta(hours=2))),
         ("temperature", 30.0, iso(t - timedelta(hours=25))))  # поза вікном
    record_id = make_record(client, auth, aquarium, t)
    data = client.get(f"/api/maintenance/{record_id}/comparison", headers=auth).json()
    temp = data["metrics"]["temperature"]
    assert temp["before"] == {"min": 25.0, "avg": 25.2, "max": 25.4, "count": 2}
    assert temp["after"]["avg"] == 24.3 and temp["delta_avg"] == -0.9
    assert data["metrics"]["ph"] == {"before": None, "after": None, "delta_avg": None}
    assert data["complete"] is True and data["window_hours"] == 24

    fresh_id = make_record(client, auth, aquarium, datetime.now(timezone.utc) - timedelta(hours=1))
    assert client.get(f"/api/maintenance/{fresh_id}/comparison", headers=auth).json()["complete"] is False
    assert client.post(f"/api/maintenance/{fresh_id}/summary", headers=auth).status_code == 409


class FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


def llm_paths(db) -> list[str]:
    import json
    return [json.loads(d)["path"] for d in db.scalars(select(AuditLog.details).where(AuditLog.action == "llm.summary").order_by(AuditLog.id))]


def test_summary_from_model_without_personal_data(client, auth, aquarium, device, db, monkeypatch):
    """Відповідь моделі (мок) зберігається; у запит не потрапляють примітка, ім'я та email."""
    t = datetime.now(timezone.utc) - timedelta(hours=30)
    send(client, device, ("ph", 7.4, iso(t - timedelta(hours=1))), ("ph", 7.0, iso(t + timedelta(hours=1))))
    record_id = make_record(client, auth, aquarium, t)
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured.update(url=url, body=json, headers=headers)
        return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "pH знизився з 7.4 до 7.0."}]}}]})

    monkeypatch.setattr(llm.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    result = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()
    assert result["llm_summary"] == "pH знизився з 7,4 до 7,0."
    sent = str(captured["body"])
    assert "Приватна" not in sent and "owner@example.com" not in sent and "Тест" not in sent
    assert captured["headers"] == {"x-goog-api-key": "test-key"} and ":generateContent" in captured["url"]
    assert captured["body"]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "minimal"}
    assert llm_paths(db) == [f"model: {llm.settings.gemini_model}"]


def test_summary_fallbacks(client, auth, aquarium, device, db, monkeypatch):
    """Без ключа, при 429/помилці мережі (після всіх повторів) - шаблон; шлях записано в журнал."""
    t = datetime.now(timezone.utc) - timedelta(hours=30)
    send(client, device, ("level", 90, iso(t - timedelta(hours=1))), ("level", 98, iso(t + timedelta(hours=1))))
    record_id = make_record(client, auth, aquarium, t)

    no_key = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()["llm_summary"]
    assert "Рівень води: середнє 90,0 % → 98,0 % (+8,0 %)" in no_key and "підміна води" in no_key

    monkeypatch.setattr(llm.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FakeResponse(429))
    client.post(f"/api/maintenance/{record_id}/summary", headers=auth)

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(llm.httpx, "post", offline)
    client.post(f"/api/maintenance/{record_id}/summary", headers=auth)
    assert llm_paths(db) == ["fallback: немає ключа", "fallback: HTTP 429", "fallback: мережа: ConnectError"]


OK_PAYLOAD = {"candidates": [{"content": {"parts": [{"text": "Температура трохи знизилась."}]}}]}
OVERLOADED = {"error": {"code": 503, "message": "The model is overloaded. Please try again later.", "status": "UNAVAILABLE"}}


def scripted_post(monkeypatch, responses: list):
    """Мок httpx.post: віддає відповіді зі списку по черзі; повертає список назв моделей у порядку викликів."""
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append(url.split("/models/")[1].split(":")[0])
        return responses.pop(0)

    monkeypatch.setattr(llm.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    return calls


def summary_record(client, auth, aquarium, device) -> int:
    t = datetime.now(timezone.utc) - timedelta(hours=30)
    send(client, device, ("temperature", 25.0, iso(t - timedelta(hours=1))), ("temperature", 24.5, iso(t + timedelta(hours=1))))
    return make_record(client, auth, aquarium, t)


def test_gemini_retry_after_503(client, auth, aquarium, device, db, monkeypatch):
    """503 на першій спробі, 200 на другій - відповідь моделі, пауза 2 с перед повтором."""
    record_id = summary_record(client, auth, aquarium, device)
    pauses = []
    monkeypatch.setattr(llm, "_pause", pauses.append)
    monkeypatch.setattr(llm.settings, "gemini_model", "main-model")
    calls = scripted_post(monkeypatch, [FakeResponse(503, OVERLOADED), FakeResponse(200, OK_PAYLOAD)])
    result = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()
    assert result["llm_summary"] == "Температура трохи знизилась."
    assert calls == ["main-model", "main-model"] and pauses == [2]
    assert llm_paths(db) == ["model: main-model"]


def test_gemini_fallback_model_after_503(client, auth, aquarium, device, db, monkeypatch):
    """Основна модель - 503 на всіх 3 спробах (паузи 2 і 4 с), запасна відповідає 200."""
    record_id = summary_record(client, auth, aquarium, device)
    pauses = []
    monkeypatch.setattr(llm, "_pause", pauses.append)
    monkeypatch.setattr(llm.settings, "gemini_model", "main-model")
    monkeypatch.setattr(llm.settings, "gemini_fallback_models", " spare-model , other-model")
    calls = scripted_post(monkeypatch, [FakeResponse(503, OVERLOADED)] * 3 + [FakeResponse(200, OK_PAYLOAD)])
    result = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()
    assert result["llm_summary"] == "Температура трохи знизилась."
    assert calls == ["main-model"] * 3 + ["spare-model"] and pauses == [2, 4]
    assert llm_paths(db) == ["model: spare-model"]


def test_gemini_all_models_overloaded(client, auth, aquarium, device, db, monkeypatch):
    """Усі моделі перевантажені - шаблон; у причині код і текст помилки Google (до 80 символів)."""
    record_id = summary_record(client, auth, aquarium, device)
    long_error = {"error": {"code": 503, "message": "Overloaded " + "x" * 200}}
    monkeypatch.setattr(llm.settings, "gemini_fallback_models", "spare-model")
    calls = scripted_post(monkeypatch, [FakeResponse(503, long_error)] * 6)
    result = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()
    assert "Температура: середнє" in result["llm_summary"] and len(calls) == 6
    [path] = llm_paths(db)
    assert path.startswith("fallback: HTTP 503: Overloaded xxx") and len(path) <= len("fallback: HTTP 503: ") + 80


def test_gemini_401_no_retry(client, auth, aquarium, device, db, monkeypatch):
    """401 (неправильний ключ) - одразу шаблон, без повторів і без запасних моделей."""
    record_id = summary_record(client, auth, aquarium, device)
    monkeypatch.setattr(llm.settings, "gemini_fallback_models", "spare-model")
    bad_key = {"error": {"code": 401, "message": "API key not valid. Please pass a valid API key.", "status": "UNAUTHENTICATED"}}
    calls = scripted_post(monkeypatch, [FakeResponse(401, bad_key)])
    result = client.post(f"/api/maintenance/{record_id}/summary", headers=auth).json()
    assert "Температура: середнє" in result["llm_summary"] and len(calls) == 1
    assert llm_paths(db) == ["fallback: HTTP 401: API key not valid. Please pass a valid API key."]


def test_gemini_timeout_retried(client, auth, aquarium, device, db, monkeypatch):
    """ReadTimeout повторюється; запит іде з таймаутом 30 с."""
    record_id = summary_record(client, auth, aquarium, device)
    timeouts = []
    answers = [httpx.ReadTimeout("slow"), FakeResponse(200, OK_PAYLOAD)]

    def fake_post(url, json, headers, timeout):
        timeouts.append(timeout)
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(llm.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    client.post(f"/api/maintenance/{record_id}/summary", headers=auth)
    assert timeouts == [30.0, 30.0]
    assert llm_paths(db) == [f"model: {llm.settings.gemini_model}"]


def test_summary_daily_limit(client, auth, aquarium, device, db, monkeypatch):
    """Після llm_daily_limit звернень за добу модель не викликається - шаблон."""
    db.execute(text("UPDATE system_settings SET value = '1' WHERE key = 'llm_daily_limit'"))
    db.commit()
    record_id = make_record(client, auth, aquarium, datetime.now(timezone.utc) - timedelta(hours=30))
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(1)
        return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "Текст моделі"}]}}]})

    monkeypatch.setattr(llm.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    client.post(f"/api/maintenance/{record_id}/summary", headers=auth)
    client.post(f"/api/maintenance/{record_id}/summary", headers=auth)
    assert len(calls) == 1
    assert llm_paths(db) == [f"model: {llm.settings.gemini_model}", "fallback: вичерпано добовий ліміт"]


def test_llm_job_processes_completed_windows(client, auth, aquarium, db):
    """Задача llm заповнює підсумки лише для записів із завершеним вікном."""
    old_id = make_record(client, auth, aquarium, datetime.now(timezone.utc) - timedelta(hours=30))
    new_id = make_record(client, auth, aquarium, datetime.now(timezone.utc) - timedelta(hours=2))
    assert llm.run_pending(db, datetime.now(timezone.utc)) == {"summarized": 1}
    db.expire_all()
    assert db.get(MaintenanceRecord, old_id).llm_summary and db.get(MaintenanceRecord, new_id).llm_summary is None


def test_calibrations_due(client, auth, device):
    """pH без калібрування - у списку як прострочене; після калібрування - next_due_at через 30 днів."""
    due = client.get("/api/calibrations/due", headers=auth).json()
    assert [(d["metric"], d["last_calibrated_at"], d["overdue"]) for d in due] == [("ph", None, True)]

    old = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
    client.post(f"/api/devices/{device['id']}/calibrations", json={"metric": "ph", "ref1": 7, "raw1": 7.1}, headers=auth)
    client.post(f"/api/devices/{device['id']}/calibrations", json={"metric": "temperature", "ref1": 25, "raw1": 25.3, "performed_at": old}, headers=auth)
    due = {d["metric"]: d for d in client.get("/api/calibrations/due", headers=auth).json()}
    assert due["ph"]["overdue"] is False and due["ph"]["next_due_at"] > datetime.now(timezone.utc).isoformat()
    assert due["temperature"]["overdue"] is True


def test_default_interval_from_settings(client, auth, aquarium, db):
    """Новий вузол без interval_s отримує default_interval_s."""
    db.execute(text("UPDATE system_settings SET value = '120' WHERE key = 'default_interval_s'"))
    db.commit()
    created = client.post("/api/devices", json={"aquarium_id": aquarium["id"], "name": "ESP32"}, headers=auth).json()
    assert created["interval_s"] == 120


def test_retention_keeps_event_measurements(client, device, db):
    """Очищення видаляє старі показання, але не ті, на які посилаються події; агрегати лишаються."""
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=100)
    send(client, device, ("leak", 1, iso(old)), ("ph", 7.0, iso(old)), ("ph", 7.1, iso(now - timedelta(days=1))))
    result = retention.run(db, now)
    assert result["deleted"] == 1
    remaining = sorted(m.metric for m in db.scalars(select(Measurement)))
    assert remaining == ["leak", "ph"]
    assert db.scalar(select(MeasurementAggregate).where(MeasurementAggregate.metric == "ph", MeasurementAggregate.period == "day")) is not None


def test_retention_repeated_runs_keep_old_aggregates(client, device, db):
    """Повторне очищення не перезаписує агрегати старих діб даними, що лишилися (лише показання з подіями)."""
    now = datetime.now(timezone.utc)
    old = (now - timedelta(days=100)).replace(hour=12, minute=0, second=0, microsecond=0)
    # Три показання старої доби; останнє (30.0 × 3 поспіль) створює подію out_of_range і не видаляється
    send(client, device, ("temperature", 25.0, iso(old)), ("temperature", 30.0, iso(old + timedelta(minutes=10))),
         ("temperature", 30.0, iso(old + timedelta(minutes=20))), ("temperature", 30.0, iso(old + timedelta(minutes=30))))

    def old_day() -> tuple:
        db.expire_all()
        row = db.scalar(select(MeasurementAggregate).where(
            MeasurementAggregate.period == "day", MeasurementAggregate.bucket_start <= old,
            MeasurementAggregate.bucket_start > old - timedelta(days=1)))
        return float(row.min_value), float(row.avg_value), row.count

    assert retention.run(db, now)["deleted"] == 3
    first = old_day()
    assert first == (25.0, 28.75, 4)
    assert retention.run(db, now + timedelta(days=1))["deleted"] == 0
    assert old_day() == first


def test_export_my_data(client, auth, aquarium, device):
    """Копія даних містить акваріуми, вузли, показання і не містить хешів."""
    send(client, device, ("ph", 7.0, "2026-12-01T10:00:00Z"))
    data = client.get("/api/users/me/export", headers=auth).json()
    assert data["user"]["email"] == "owner@example.com" and "password_hash" not in data["user"]
    assert len(data["aquariums"]) == 1 and len(data["measurements"]) == 1
    assert "api_key_hash" not in data["devices"][0]
    assert any(e["action"] == "auth.login" for e in data["audit_log"])


def test_user_actions_audited(client, auth, db):
    """Вхід, невдалий вхід, реєстрація, зміна і видалення акаунта записуються в журнал."""
    client.post("/api/auth/login", data={"username": "owner@example.com", "password": "wrong-pass"})
    client.put("/api/users/me", json={"full_name": "Нове ім'я"}, headers=auth)
    client.delete("/api/users/me", headers=auth)
    actions = list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))
    assert actions == ["auth.register", "auth.login", "auth.login_failed", "user.update", "user.delete"]


def test_unhandled_error_returns_500_and_logged(client, db, monkeypatch):
    """Непередбачена помилка: 500 з коротким текстом і запис error у журналі."""
    def boom(*args, **kwargs):
        raise RuntimeError("секретні подробиці")

    monkeypatch.setattr("app.routers.health.HealthOut", boom)
    with TestClient(app, raise_server_exceptions=False) as raw_client:
        response = raw_client.get("/api/health")
    assert response.status_code == 500 and response.json() == {"detail": "Внутрішня помилка сервера"}
    assert db.scalar(select(AuditLog.action).where(AuditLog.action == "error")) == "error"

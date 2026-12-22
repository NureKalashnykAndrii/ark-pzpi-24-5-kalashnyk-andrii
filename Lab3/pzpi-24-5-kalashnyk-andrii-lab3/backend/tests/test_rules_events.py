"""Тести контролю якості, правил, подій та сповіщень."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import AuditLog, Event, Measurement
from app.services import notifier
from tests.helpers import at, send, series


def qualities(db, metric: str) -> list[str]:
    """Якість показань параметра в хронологічному порядку."""
    query = select(Measurement.quality).where(Measurement.metric == metric).order_by(Measurement.measured_at)
    return list(db.scalars(query))


def events(db) -> list[Event]:
    db.expire_all()
    return list(db.scalars(select(Event).order_by(Event.id)))


@pytest.mark.parametrize(
    ("metric", "value"),
    [("temperature", -127), ("temperature", 85), ("ph", 14.5), ("level", 120), ("ph", -1)],
)
def test_quality_invalid_out_of_physical_range(client, device, db, metric, value):
    """Значення поза фізичним діапазоном (обрив DS18B20 = −127, збій живлення = 85) — invalid."""
    send(client, device, (metric, value, at(0)))
    assert qualities(db, metric) == ["invalid"]


def test_quality_valid_and_jump_suspect(client, device, db):
    """Стрибок > 2 °C за ≤ 15 хв — suspect; той самий стрибок через 20 хв — valid."""
    send(client, device, ("temperature", 25.0, at(0)), ("temperature", 27.5, at(10)), ("temperature", 25.2, at(30)))
    assert qualities(db, "temperature") == ["valid", "suspect", "valid"]


def test_quality_jump_ignores_invalid_previous(client, device, db):
    """Попереднє invalid-показання не враховується при перевірці стрибка."""
    send(client, device, ("ph", 7.0, at(0)), ("ph", 20, at(5)), ("ph", 7.2, at(10)))
    assert qualities(db, "ph") == ["valid", "invalid", "valid"]


def test_quality_stuck_value(client, device, db):
    """30 абсолютно однакових показань температури поспіль — 30-те suspect."""
    send(client, device, *series("temperature", [25.0] * 30))
    result = qualities(db, "temperature")
    assert result[:29] == ["valid"] * 29 and result[29] == "suspect"


def test_quality_stuck_not_for_level(client, device, db):
    """Для рівня води правило «застиглого» значення не застосовується."""
    send(client, device, *series("level", [95.0] * 30))
    assert set(qualities(db, "level")) == {"valid"}


def test_out_of_range_after_consecutive(client, device, db):
    """Подія out_of_range — лише після 3 показань поспіль поза межами профілю; дубль не створюється."""
    first = send(client, device, *series("temperature", [28.0, 28.1]))
    assert first["events_created"] == 0
    second = send(client, device, *series("temperature", [28.2, 28.3, 28.4], start=20))
    assert second["events_created"] == 1
    created = events(db)
    assert [(e.type, e.measurement.metric, float(e.measurement.value)) for e in created] == [("out_of_range", "temperature", 28.2)]
    assert created[0].last_notified_at is not None


def test_out_of_range_interrupted_series(client, device, db):
    """Показання в межах перериває серію — подія не створюється."""
    result = send(client, device, *series("ph", [8.0, 8.0, 7.0, 8.0, 8.0]))
    assert result["events_created"] == 0


def test_out_of_range_needs_profile(client, auth, aquarium, device):
    """Акваріум без профілю — подій виходу за межі немає."""
    client.put(f"/api/aquariums/{aquarium['id']}", json={"profile_id": None}, headers=auth)
    assert send(client, device, *series("temperature", [30.0] * 4))["events_created"] == 0


def test_invalid_not_used_in_range_rule_and_fault(client, device, db):
    """Недостовірні показання не рахуються як вихід за межі; 3 поспіль — sensor_fault, без дубля."""
    result = send(client, device, *series("temperature", [-127, -127, -127, -127]))
    assert result["events_created"] == 1
    assert [e.type for e in events(db)] == ["sensor_fault"]


def test_leak_immediate_and_no_duplicates(client, device, db):
    """Протікання — подія з першого показання 1; поки подія відкрита, нових немає."""
    assert send(client, device, ("leak", 0, at(0)), ("leak", 1, at(10)))["events_created"] == 1
    assert send(client, device, ("leak", 1, at(20)))["events_created"] == 0
    assert [e.type for e in events(db)] == ["leak"]


def test_resent_batch_creates_no_events(client, device, db):
    """Повторне отримання того ж пакета (буфер ESP32) не обробляється вдруге."""
    body = series("temperature", [29.0] * 3)
    assert send(client, device, *body)["events_created"] == 1
    again = send(client, device, *body)
    assert again == {"accepted": 0, "duplicates": 3, "events_created": 0}
    assert len(events(db)) == 1


def test_acknowledge_and_resolve_lifecycle(client, auth, aquarium, device, db, other_auth):
    """Підтвердження двічі — 409; усунення поки параметр поза межами — 409; після нормалізації — ок."""
    send(client, device, *series("temperature", [29.0] * 3))
    event_id = events(db)[0].id
    assert client.post(f"/api/events/{event_id}/acknowledge", headers=other_auth).status_code == 404

    ack = client.post(f"/api/events/{event_id}/acknowledge", headers=auth)
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged"
    assert client.post(f"/api/events/{event_id}/acknowledge", headers=auth).status_code == 409

    not_yet = client.post(f"/api/events/{event_id}/resolve", headers=auth)
    assert not_yet.status_code == 409 and "поза межами" in not_yet.json()["detail"]

    send(client, device, ("temperature", 25.0, at(60)))
    resolved = client.post(f"/api/events/{event_id}/resolve", headers=auth)
    assert resolved.status_code == 200 and resolved.json()["status"] == "resolved"
    assert client.post(f"/api/events/{event_id}/resolve", headers=auth).status_code == 409
    assert client.post(f"/api/events/{event_id}/acknowledge", headers=auth).status_code == 409

    actions = list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))
    assert {"event.notify", "event.acknowledge", "event.resolve"} <= set(actions)
    # після усунення нова серія поза межами знову створює подію
    assert send(client, device, *series("temperature", [29.0] * 3, start=70))["events_created"] == 1


def test_resolve_leak_and_fault_rules(client, auth, device, db):
    """leak усувається лише після значення 0; sensor_fault — після не-invalid показання. Без підтвердження."""
    send(client, device, ("leak", 1, at(0)), *series("ph", [20, 20, 20]))
    leak, fault = sorted(events(db), key=lambda e: e.type)
    assert client.post(f"/api/events/{leak.id}/resolve", headers=auth).status_code == 409
    assert client.post(f"/api/events/{fault.id}/resolve", headers=auth).status_code == 409
    send(client, device, ("leak", 0, at(40)), ("ph", 7.0, at(40)))
    assert client.post(f"/api/events/{leak.id}/resolve", headers=auth).status_code == 200
    assert client.post(f"/api/events/{fault.id}/resolve", headers=auth).status_code == 200


def test_notification_repeat_by_time(client, auth, device, db):
    """Повтор сповіщень: через > notify_repeat_min хвилин — так, раніше — ні, після підтвердження — ні."""
    sent = []

    class Recorder(notifier.Notifier):
        def send(self, user, event):
            sent.append((user.email, event.type))

    original = notifier.notifier
    notifier.notifier = Recorder()
    try:
        send(client, device, ("leak", 1, at(0)))
        assert sent == [("owner@example.com", "leak")]
        event = events(db)[0]
        first = event.last_notified_at
        assert notifier.repeat_due(db, first + timedelta(minutes=10)) == {"notified": 0}
        assert notifier.repeat_due(db, first + timedelta(minutes=16)) == {"notified": 1}
        assert len(sent) == 2
        client.post(f"/api/events/{event.id}/acknowledge", headers=auth)
        db.expire_all()
        assert notifier.repeat_due(db, datetime.now(timezone.utc) + timedelta(hours=5)) == {"notified": 0}
    finally:
        notifier.notifier = original

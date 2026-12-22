"""Життєвий цикл подій: створення, підтвердження, усунення.

Статус не зберігається: resolved_at → усунено, acknowledged_at → підтверджено, інакше активна.
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Aquarium, Event, LimitProfile, Measurement, User
from app.services import notifier
from app.services.audit import audit
from app.services.errors import Conflict, NotFound

# Які поля профілю задають межі для кожного параметра
PROFILE_FIELDS = {"temperature": ("temp_min", "temp_max"), "ph": ("ph_min", "ph_max"), "level": ("level_min", "level_max")}


def in_bounds(profile: LimitProfile, metric: str, value: Decimal) -> bool:
    """Чи лежить значення в межах профілю (межі включно)."""
    low_field, high_field = PROFILE_FIELDS[metric]
    return getattr(profile, low_field) <= value <= getattr(profile, high_field)


def find_open(db: Session, aquarium_id: int, event_type: str, metric: str) -> Event | None:
    """Відкрита (неусунена) подія цього типу для акваріума і параметра."""
    query = (
        select(Event)
        .join(Event.measurement)
        .where(
            Event.type == event_type,
            Event.resolved_at.is_(None),
            Measurement.aquarium_id == aquarium_id,
            Measurement.metric == metric,
        )
        .limit(1)
    )
    return db.scalar(query)


def create(db: Session, measurement: Measurement, event_type: str, now: datetime) -> Event:
    """Створює подію і одразу сповіщає власника (без commit)."""
    event = Event(measurement=measurement, type=event_type, created_at=now)
    db.add(event)
    db.flush()
    notifier.notify(db, event, now)
    return event


def get_owned(db: Session, event_id: int, user: User) -> Event:
    """Подія з акваріума користувача; чужа або неіснуюча — NotFound."""
    query = (
        select(Event)
        .join(Event.measurement)
        .join(Measurement.aquarium)
        .where(Event.id == event_id, Aquarium.owner_id == user.id)
    )
    event = db.scalar(query)
    if event is None:
        raise NotFound("Подію не знайдено")
    return event


def _latest(db: Session, aquarium_id: int, metric: str, usable_only: bool) -> Measurement | None:
    """Останнє за часом показання параметра (usable_only — лише не-invalid)."""
    query = select(Measurement).where(Measurement.aquarium_id == aquarium_id, Measurement.metric == metric)
    if usable_only:
        query = query.where(Measurement.quality != "invalid")
    return db.scalar(query.order_by(Measurement.measured_at.desc()).limit(1))


def why_not_normal(db: Session, event: Event) -> str | None:
    """Перевіряє, чи повернувся параметр у норму. Повертає пояснення, якщо ні, або None."""
    m = event.measurement
    aquarium = m.aquarium
    if event.type == "out_of_range":
        latest = _latest(db, aquarium.id, m.metric, usable_only=True)
        if aquarium.profile is not None and latest is not None and not in_bounds(aquarium.profile, m.metric, latest.value):
            return f"Параметр {m.metric} досі поза межами профілю (останнє значення {latest.value})"
    elif event.type == "leak":
        latest = _latest(db, aquarium.id, "leak", usable_only=False)
        if latest is not None and latest.value != 0:
            return "Датчик досі фіксує протікання"
    elif event.type == "sensor_fault":
        latest = _latest(db, aquarium.id, m.metric, usable_only=False)
        if latest is not None and latest.quality == "invalid":
            return f"Датчик {m.metric} досі передає недостовірні значення"
    return None


def acknowledge(db: Session, event: Event, user: User, now: datetime) -> Event:
    """Підтвердження «я бачу проблему»: можливе лише для активної події."""
    if event.resolved_at is not None:
        raise Conflict("Подію вже усунено")
    if event.acknowledged_at is not None:
        raise Conflict("Подію вже підтверджено")
    event.acknowledged_at = now
    audit(db, user.id, "event.acknowledge", {"event_id": event.id})
    db.commit()
    return event


def resolve(db: Session, event: Event, user: User, now: datetime) -> Event:
    """Усунення події: лише якщо параметр повернувся в норму. Підтвердження не обов'язкове."""
    if event.resolved_at is not None:
        raise Conflict("Подію вже усунено")
    reason = why_not_normal(db, event)
    if reason is not None:
        raise Conflict(reason)
    event.resolved_at = now
    audit(db, user.id, "event.resolve", {"event_id": event.id})
    db.commit()
    return event

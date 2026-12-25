"""Зведення для карток акваріумів: межі, вузол, останні показання і стан одним запитом клієнта."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import METRICS, Aquarium, Device, Event, Measurement, User
from app.services.admin import is_online

# Стан за типом неусуненої події, від найважливішого
EVENT_STATES = (("leak", "leak"), ("sensor_fault", "fault"), ("out_of_range", "deviation"))


def _latest_readings(db: Session, owner_id: int) -> dict[int, dict[str, Measurement]]:
    """Останнє показання за кожним параметром для кожного акваріума користувача."""
    result: dict[int, dict[str, Measurement]] = {}
    for metric in METRICS:
        # Окремий підзапит на параметр читає по одному рядку з індексу, а не всю історію
        latest_id = (
            select(Measurement.id)
            .where(Measurement.aquarium_id == Aquarium.id, Measurement.metric == metric)
            .order_by(Measurement.measured_at.desc())
            .limit(1)
            .correlate(Aquarium)
            .scalar_subquery()
        )
        ids = select(latest_id).select_from(Aquarium).where(Aquarium.owner_id == owner_id)
        for m in db.scalars(select(Measurement).where(Measurement.id.in_(ids))):
            result.setdefault(m.aquarium_id, {})[metric] = m
    return result


def _open_events(db: Session, owner_id: int) -> dict[int, dict[str, int]]:
    """Кількість неусунених подій за типами для кожного акваріума користувача."""
    query = (
        select(Measurement.aquarium_id, Event.type, func.count())
        .join(Event.measurement)
        .join(Measurement.aquarium)
        .where(Aquarium.owner_id == owner_id, Event.resolved_at.is_(None))
        .group_by(Measurement.aquarium_id, Event.type)
    )
    result: dict[int, dict[str, int]] = {}
    for aquarium_id, event_type, count in db.execute(query):
        result.setdefault(aquarium_id, {})[event_type] = count
    return result


def _state(open_events: dict[str, int], device: dict | None) -> str:
    """Стан акваріума за пріоритетом: події важливіші за зв'язок із вузлом."""
    for event_type, state in EVENT_STATES:
        if open_events.get(event_type):
            return state
    if device is None:
        return "no_device"
    return "normal" if device["online"] else "offline"


def _device(device: Device | None, now: datetime) -> dict | None:
    """Коротко про вузол; відкликаний вузол вважається таким, що не на зв'язку."""
    if device is None:
        return None
    return {
        "id": device.id,
        "name": device.name,
        "online": device.is_active and is_online(device, now),
        "last_seen_at": device.last_seen_at,
        "interval_s": device.interval_s,
    }


def build(db: Session, user: User, now: datetime) -> list[dict]:
    """Картки всіх акваріумів користувача, впорядковані за id."""
    readings = _latest_readings(db, user.id)
    events = _open_events(db, user.id)
    aquariums = db.scalars(
        select(Aquarium)
        .where(Aquarium.owner_id == user.id)
        .options(selectinload(Aquarium.profile), selectinload(Aquarium.device))
        .order_by(Aquarium.id)
    )
    result = []
    for aquarium in aquariums:
        device = _device(aquarium.device, now)
        open_events = events.get(aquarium.id, {})
        result.append(
            {
                **{column.key: getattr(aquarium, column.key) for column in Aquarium.__table__.columns},
                "limits": aquarium.profile,
                "device": device,
                "readings": readings.get(aquarium.id, {}),
                "open_events": sum(open_events.values()),
                "state": _state(open_events, device),
            }
        )
    return result

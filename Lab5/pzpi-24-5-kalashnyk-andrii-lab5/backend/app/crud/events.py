"""Читання подій."""
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Aquarium, Event, Measurement

# Статус події обчислюється з дат: resolved_at → resolved, acknowledged_at → acknowledged, інакше active
STATUS = case(
    (Event.resolved_at.is_not(None), "resolved"),
    (Event.acknowledged_at.is_not(None), "acknowledged"),
    else_="active",
)


def list_for_aquarium(db: Session, aquarium_id: int, status: str | None, limit: int, offset: int) -> list[dict]:
    """Події акваріума (через показання, що їх спричинили), найновіші спочатку; фільтр за обчисленим статусом."""
    query = (
        select(Event, Measurement, STATUS.label("status"))
        .join(Event.measurement)
        .where(Measurement.aquarium_id == aquarium_id)
        .order_by(Event.created_at.desc(), Event.id.desc())
    )
    if status:
        query = query.where(STATUS == status)
    return [_row(event, m, event_status) for event, m, event_status in db.execute(query.limit(limit).offset(offset))]


def list_for_owner(db: Session, owner_id: int, status: str | None, limit: int, offset: int) -> list[dict]:
    """Події всіх акваріумів користувача з назвою акваріума, найновіші спочатку."""
    query = (
        select(Event, Measurement, STATUS.label("status"), Aquarium.name)
        .join(Event.measurement)
        .join(Measurement.aquarium)
        .where(Aquarium.owner_id == owner_id)
        .order_by(Event.created_at.desc(), Event.id.desc())
    )
    if status:
        query = query.where(STATUS == status)
    return [
        {**_row(event, m, event_status), "aquarium_id": m.aquarium_id, "aquarium_name": name}
        for event, m, event_status, name in db.execute(query.limit(limit).offset(offset))
    ]


def _row(event: Event, m: Measurement, event_status: str) -> dict:
    """Подія разом із даними показання, що її спричинило."""
    return {
        "id": event.id,
        "measurement_id": event.measurement_id,
        "type": event.type,
        "status": event_status,
        "created_at": event.created_at,
        "last_notified_at": event.last_notified_at,
        "acknowledged_at": event.acknowledged_at,
        "resolved_at": event.resolved_at,
        "metric": m.metric,
        "value": m.value,
        "measured_at": m.measured_at,
    }


def to_dict(event: Event) -> dict:
    """Одна подія у форматі відповіді API (статус обчислюється з дат)."""
    if event.resolved_at is not None:
        event_status = "resolved"
    elif event.acknowledged_at is not None:
        event_status = "acknowledged"
    else:
        event_status = "active"
    return _row(event, event.measurement, event_status)

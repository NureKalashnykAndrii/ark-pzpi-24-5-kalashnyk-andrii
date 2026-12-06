"""Читання подій."""
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Event, Measurement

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
    result = []
    for event, m, event_status in db.execute(query.limit(limit).offset(offset)):
        result.append(
            {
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
        )
    return result

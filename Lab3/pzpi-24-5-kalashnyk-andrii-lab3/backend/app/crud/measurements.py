"""Читання показань датчиків (збереження пакета — у services/measurements.py)."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Measurement


def list_for_aquarium(
    db: Session,
    aquarium_id: int,
    metric: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
    limit: int,
) -> list[Measurement]:
    """Показання акваріума за фільтрами, за зростанням часу.

    Якщо записів більше за limit, повертаються найновіші limit записів (теж за зростанням часу) —
    так графік завжди показує актуальні дані.
    """
    query = select(Measurement).where(Measurement.aquarium_id == aquarium_id)
    if metric:
        query = query.where(Measurement.metric == metric)
    if date_from:
        query = query.where(Measurement.measured_at >= date_from)
    if date_to:
        query = query.where(Measurement.measured_at <= date_to)
    query = query.order_by(Measurement.measured_at.desc(), Measurement.id.desc()).limit(limit)
    return list(reversed(db.scalars(query).all()))

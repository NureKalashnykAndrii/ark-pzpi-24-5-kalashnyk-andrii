"""CRUD для показань датчиків."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.crud import devices as devices_crud
from app.models import Device, Measurement
from app.schemas.measurement import MeasurementBatch


def save_batch(db: Session, device: Device, batch: MeasurementBatch) -> tuple[int, int]:
    """Зберігає пакет показань ідемпотентно (INSERT … ON CONFLICT DO NOTHING).

    Повертає (прийнято, дублікатів). Також оновлює last_seen_at і версію прошивки вузла.
    """
    rows = [
        {
            "device_id": device.id,
            "aquarium_id": device.aquarium_id,
            "metric": r.metric,
            "value": r.value,
            "raw_value": r.raw_value,
            "measured_at": r.measured_at,
        }
        for r in batch.readings
    ]
    query = (
        insert(Measurement)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["device_id", "metric", "measured_at"])
        .returning(Measurement.id)
    )
    accepted = len(db.execute(query).all())
    devices_crud.touch(db, device, batch.firmware_version)
    db.commit()
    return accepted, len(rows) - accepted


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

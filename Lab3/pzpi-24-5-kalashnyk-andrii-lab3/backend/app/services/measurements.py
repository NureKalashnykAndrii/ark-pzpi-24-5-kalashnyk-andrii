"""Обробка показань від вузла: збереження, контроль якості, правила, події."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.crud import devices as devices_crud
from app.models import Device, Measurement
from app.schemas.measurement import MeasurementBatch
from app.services import quality, rules


def process_rows(db: Session, rows: list[dict], now: datetime) -> tuple[int, int]:
    """Зберігає показання і обробляє кожне нове в хронологічному порядку (без commit).

    1. INSERT … ON CONFLICT DO NOTHING RETURNING id — дублікати не зберігаються і не обробляються повторно.
    2. Для кожного нового показання: контроль якості → quality.
    3. Перевірка правил → можливо, нова подія і сповіщення.
    Повертає (скільки нових показань, скільки створено подій).
    """
    query = (
        insert(Measurement)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["device_id", "metric", "measured_at"])
        .returning(Measurement.id)
    )
    new_ids = list(db.scalars(query))
    events_created = 0
    if new_ids:
        new_rows = db.scalars(
            select(Measurement).where(Measurement.id.in_(new_ids)).order_by(Measurement.measured_at, Measurement.id)
        )
        for m in new_rows:
            m.quality = quality.classify(db, m)
            db.flush()  # наступні перевірки мають бачити якість цього показання
            events_created += len(rules.check_measurement(db, m, now))
    return len(new_ids), events_created


def ingest_batch(db: Session, device: Device, batch: MeasurementBatch, now: datetime) -> dict:
    """Приймає пакет від вузла: обробка показань, оновлення last_seen_at і прошивки — одна транзакція."""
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
    accepted, events_created = process_rows(db, rows, now)
    devices_crud.touch(db, device, batch.firmware_version)
    db.commit()
    return {"accepted": accepted, "duplicates": len(rows) - accepted, "events_created": events_created}

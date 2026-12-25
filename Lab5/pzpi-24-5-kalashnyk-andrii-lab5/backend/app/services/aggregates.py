"""Агрегати показань: мінімум, максимум, середнє і кількість за годину та добу.

Година рахується за UTC, доба - за часовим поясом власника акваріума (users.timezone);
bucket_start завжди зберігається в UTC. Недостовірні (invalid) показання не враховуються.
"""
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import MeasurementAggregate

# Перерахунок останніх 48 годин враховує і пізні пакети з буфера ESP32
ROLLUP_HOURS = 48

_UPSERT = """
    ON CONFLICT (aquarium_id, metric, period, bucket_start) DO UPDATE
    SET min_value = EXCLUDED.min_value, max_value = EXCLUDED.max_value,
        avg_value = EXCLUDED.avg_value, count = EXCLUDED.count
"""
# Лише дописати відсутні агрегати, наявні не чіпати
_KEEP = """
    ON CONFLICT (aquarium_id, metric, period, bucket_start) DO NOTHING
"""

_HOURLY_SELECT = """
    INSERT INTO measurement_aggregates (aquarium_id, metric, period, bucket_start, min_value, max_value, avg_value, count)
    SELECT aquarium_id, metric, 'hour', date_trunc('hour', measured_at),
           min(value), max(value), round(avg(value), 3), count(*)
    FROM measurements
    WHERE quality <> 'invalid'
      AND measured_at >= date_trunc('hour', CAST(:start AS timestamptz))
      AND measured_at < date_trunc('hour', CAST(:end AS timestamptz)) + interval '1 hour'
    GROUP BY aquarium_id, metric, date_trunc('hour', measured_at)
"""

# Доба власника: date_trunc у його поясі, потім назад в UTC. Дані беремо з запасом 2 доби,
# щоб кожна доба, що перетинає [start; end), була порахована повністю
_DAILY_SELECT = """
    INSERT INTO measurement_aggregates (aquarium_id, metric, period, bucket_start, min_value, max_value, avg_value, count)
    SELECT * FROM (
        SELECT m.aquarium_id, m.metric, 'day' AS period,
               date_trunc('day', m.measured_at AT TIME ZONE u.timezone) AT TIME ZONE u.timezone AS bucket_start,
               min(m.value), max(m.value), round(avg(m.value), 3), count(*)
        FROM measurements m
        JOIN aquariums a ON a.id = m.aquarium_id
        JOIN users u ON u.id = a.owner_id
        WHERE m.quality <> 'invalid'
          AND m.measured_at >= CAST(:start AS timestamptz) - interval '2 days'
          AND m.measured_at < CAST(:end AS timestamptz) + interval '2 days'
        GROUP BY m.aquarium_id, m.metric, u.timezone, date_trunc('day', m.measured_at AT TIME ZONE u.timezone)
    ) AS days
    WHERE bucket_start < CAST(:end AS timestamptz) AND bucket_start + interval '1 day' > CAST(:start AS timestamptz)
"""


def recompute(db: Session, start: datetime, end: datetime, overwrite: bool = True) -> None:
    """Рахує агрегати всіх годин і діб, що перетинають проміжок [start; end). Без commit.

    overwrite=True - наявні агрегати перезаписуються (upsert); overwrite=False - лише дописуються відсутні
    (так очищення не зіпсує агрегати старих періодів, від яких лишилися тільки показання з подіями).
    """
    params = {"start": start, "end": end}
    conflict = _UPSERT if overwrite else _KEEP
    db.execute(text(_HOURLY_SELECT + conflict), params)
    db.execute(text(_DAILY_SELECT + conflict), params)


def rollup(db: Session, now: datetime) -> dict:
    """Задача планувальника: перерахунок агрегатів за останні 48 годин."""
    recompute(db, now - timedelta(hours=ROLLUP_HOURS), now)
    db.commit()
    return {"from": now - timedelta(hours=ROLLUP_HOURS), "to": now}


def list_for_aquarium(
    db: Session, aquarium_id: int, metric: str, period: str, date_from: datetime | None, date_to: datetime | None
) -> list[MeasurementAggregate]:
    """Агрегати акваріума за параметром і періодом, за зростанням часу."""
    query = select(MeasurementAggregate).where(
        MeasurementAggregate.aquarium_id == aquarium_id,
        MeasurementAggregate.metric == metric,
        MeasurementAggregate.period == period,
    )
    if date_from:
        query = query.where(MeasurementAggregate.bucket_start >= date_from)
    if date_to:
        query = query.where(MeasurementAggregate.bucket_start <= date_to)
    return list(db.scalars(query.order_by(MeasurementAggregate.bucket_start)))

"""Очищення старих сирих показань (строк зберігання - raw_retention_days)."""
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session

from app.models import Event, Measurement
from app.services import aggregates
from app.services import settings as settings_service


def run(db: Session, now: datetime) -> dict:
    """Задача планувальника (раз на добу).

    1. Дописує відсутні агрегати за період, що видаляється, - щоб статистика не загубилася.
       Наявні агрегати не перезаписуються: при повторних запусках від старих періодів лишаються
       лише показання з подіями, і перерахунок за ними зіпсував би статистику.
    2. Видаляє показання, старші за raw_retention_days, крім тих, на які посилаються події.
    """
    cutoff = now - timedelta(days=settings_service.get_int(db, "raw_retention_days"))
    oldest = db.scalar(select(func.min(Measurement.measured_at)).where(Measurement.measured_at < cutoff))
    if oldest is None:
        return {"deleted": 0, "cutoff": cutoff}
    aggregates.recompute(db, oldest, cutoff, overwrite=False)
    referenced = exists().where(Event.measurement_id == Measurement.id)
    result = db.execute(delete(Measurement).where(Measurement.measured_at < cutoff, ~referenced))
    db.commit()
    return {"deleted": result.rowcount, "cutoff": cutoff}

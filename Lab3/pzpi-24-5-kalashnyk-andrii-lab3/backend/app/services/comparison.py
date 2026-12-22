"""Порівняння параметрів води «до» і «після» обслуговування."""
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import MaintenanceRecord, Measurement
from app.services import settings as settings_service

COMPARED_METRICS = ("temperature", "ph", "level")


def _stats(db: Session, aquarium_id: int, metric: str, conditions) -> dict | None:
    """min/avg/max/count достовірних показань у вікні; None, якщо даних немає."""
    query = select(
        func.min(Measurement.value), func.avg(Measurement.value), func.max(Measurement.value), func.count()
    ).where(Measurement.aquarium_id == aquarium_id, Measurement.metric == metric, Measurement.quality != "invalid", *conditions)
    low, avg, high, count = db.execute(query).one()
    if not count:
        return None
    return {"min": float(low), "avg": round(float(avg), 3), "max": float(high), "count": count}


def compare(db: Session, record: MaintenanceRecord, now: datetime) -> dict:
    """Вікно W = comparison_window_h. «До» = [t−W; t), «після» = (t; t+W].

    complete = true, коли вікно «після» вже минуло (now ≥ t+W).
    """
    window = timedelta(hours=settings_service.get_int(db, "comparison_window_h"))
    t = record.performed_at
    metrics = {}
    for metric in COMPARED_METRICS:
        before = _stats(db, record.aquarium_id, metric, (Measurement.measured_at >= t - window, Measurement.measured_at < t))
        after = _stats(db, record.aquarium_id, metric, (Measurement.measured_at > t, Measurement.measured_at <= t + window))
        delta = round(after["avg"] - before["avg"], 3) if before and after else None
        metrics[metric] = {"before": before, "after": after, "delta_avg": delta}
    return {
        "maintenance_id": record.id,
        "type": record.type,
        "performed_at": t,
        "window_hours": int(window.total_seconds() // 3600),
        "complete": now >= t + window,
        "metrics": metrics,
    }

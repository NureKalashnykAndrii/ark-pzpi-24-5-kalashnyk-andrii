"""Копія всіх даних користувача (право на доступ до даних, GDPR)."""
from datetime import datetime

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.models import (
    Aquarium,
    AuditLog,
    Calibration,
    Device,
    Event,
    LimitProfile,
    MaintenanceRecord,
    Measurement,
    MeasurementAggregate,
    User,
)

# Поля, які не віддаються навіть власнику: хеші пароля і ключа пристрою
HIDDEN = {"password_hash", "api_key_hash"}


def _row(obj) -> dict:
    """ORM-об'єкт → словник зі значеннями стовпців (без прихованих полів)."""
    return {c.key: getattr(obj, c.key) for c in inspect(obj).mapper.column_attrs if c.key not in HIDDEN}


def export_user(db: Session, user: User, now: datetime) -> dict:
    """Усі дані користувача одним JSON: профіль, профілі меж, акваріуми з вузлами, калібруваннями,
    показаннями, подіями, агрегатами й журналом обслуговування, а також його записи в журналі аудиту."""
    aquarium_ids = select(Aquarium.id).where(Aquarium.owner_id == user.id)
    device_ids = select(Device.id).where(Device.aquarium_id.in_(aquarium_ids))
    measurement_ids = select(Measurement.id).where(Measurement.aquarium_id.in_(aquarium_ids))

    def rows(query) -> list[dict]:
        return [_row(o) for o in db.scalars(query)]

    return {
        "exported_at": now,
        "user": _row(user),
        "limit_profiles": rows(select(LimitProfile).where(LimitProfile.owner_id == user.id).order_by(LimitProfile.id)),
        "aquariums": rows(select(Aquarium).where(Aquarium.owner_id == user.id).order_by(Aquarium.id)),
        "devices": rows(select(Device).where(Device.id.in_(device_ids)).order_by(Device.id)),
        "calibrations": rows(select(Calibration).where(Calibration.device_id.in_(device_ids)).order_by(Calibration.id)),
        "maintenance_records": rows(
            select(MaintenanceRecord).where(MaintenanceRecord.aquarium_id.in_(aquarium_ids)).order_by(MaintenanceRecord.id)
        ),
        "events": rows(select(Event).where(Event.measurement_id.in_(measurement_ids)).order_by(Event.id)),
        "measurements": rows(select(Measurement).where(Measurement.aquarium_id.in_(aquarium_ids)).order_by(Measurement.id)),
        "measurement_aggregates": rows(
            select(MeasurementAggregate).where(MeasurementAggregate.aquarium_id.in_(aquarium_ids)).order_by(MeasurementAggregate.id)
        ),
        "audit_log": rows(select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.id)),
    }

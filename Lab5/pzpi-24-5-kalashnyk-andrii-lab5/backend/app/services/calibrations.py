"""Нагадування про калібрування датчиків."""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.crud import calibrations as calibrations_crud
from app.models import Aquarium, Device, User
from app.services import settings as settings_service


def due_list(db: Session, user: User, now: datetime) -> list[dict]:
    """Для кожного вузла користувача: дата останнього калібрування pH і температури, коли наступне,
    чи прострочено. pH без жодного калібрування теж потрапляє в список (як прострочене);
    температуру без калібрування не показуємо - датчик DS18B20 працює і без нього."""
    days = settings_service.get_int(db, "calibration_interval_days")
    devices = db.scalars(
        select(Device)
        .join(Device.aquarium)
        .where(Aquarium.owner_id == user.id)
        .options(selectinload(Device.aquarium))
        .order_by(Device.id)
    )
    result = []
    for device in devices:
        for metric in ("ph", "temperature"):
            cal = calibrations_crud.latest_for_device(db, device.id, metric)
            if cal is None and metric == "temperature":
                continue
            next_due = cal.performed_at + timedelta(days=days) if cal else None
            result.append(
                {
                    "device_id": device.id,
                    "device_name": device.name,
                    "aquarium_id": device.aquarium_id,
                    "aquarium_name": device.aquarium.name,
                    "metric": metric,
                    "last_calibrated_at": cal.performed_at if cal else None,
                    "next_due_at": next_due,
                    "overdue": next_due is None or next_due <= now,
                }
            )
    return result

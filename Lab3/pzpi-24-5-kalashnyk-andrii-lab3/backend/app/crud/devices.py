"""CRUD для вимірювальних вузлів."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Aquarium, Device, Measurement
from app.schemas.device import DeviceCreate, DeviceUpdate
from app.security import generate_device_key, hash_device_key


def list_for_owner(db: Session, owner_id: int, limit: int, offset: int) -> list[Device]:
    """Вузли на акваріумах користувача (власник вузла = власник акваріума)."""
    query = select(Device).join(Device.aquarium).where(Aquarium.owner_id == owner_id).order_by(Device.id)
    return list(db.scalars(query.limit(limit).offset(offset)))


def get_owned(db: Session, device_id: int, owner_id: int) -> Device | None:
    """Вузол за id, лише якщо його акваріум належить користувачу."""
    query = select(Device).join(Device.aquarium).where(Device.id == device_id, Aquarium.owner_id == owner_id)
    return db.scalar(query)


def create(db: Session, data: DeviceCreate, default_interval_s: int) -> tuple[Device, str]:
    """Створює вузол. Повертає (вузол, ключ); у БД зберігається лише SHA-256 ключа.

    Якщо період вимірювань не передано — береться default_interval_s.
    """
    api_key = generate_device_key()
    values = data.model_dump()
    if values["interval_s"] is None:
        values["interval_s"] = default_interval_s
    device = Device(**values, api_key_hash=hash_device_key(api_key))
    db.add(device)
    db.commit()
    db.refresh(device)
    return device, api_key


def update(db: Session, device: Device, data: DeviceUpdate) -> Device:
    """Змінює назву, період вимірювань або активність вузла."""
    for name, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(device, name, value)
    db.commit()
    db.refresh(device)
    return device


def delete(db: Session, device: Device) -> None:
    """Видаляє вузол; його показання лишаються за акваріумом (device_id стає NULL)."""
    db.delete(device)
    db.commit()


def latest_readings(db: Session, device_id: int) -> list[Measurement]:
    """Останнє показання вузла за кожним параметром (PostgreSQL DISTINCT ON)."""
    query = (
        select(Measurement)
        .where(Measurement.device_id == device_id)
        .distinct(Measurement.metric)
        .order_by(Measurement.metric, Measurement.measured_at.desc())
    )
    return list(db.scalars(query))


def touch(db: Session, device: Device, firmware_version: str | None) -> None:
    """Фіксує, що вузол вийшов на зв'язок, і оновлює версію прошивки (без commit)."""
    device.last_seen_at = datetime.now(timezone.utc)
    if firmware_version:
        device.firmware_version = firmware_version

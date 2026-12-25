"""CRUD для журналу обслуговування."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.media import delete_photos
from app.models import Aquarium, MaintenanceRecord
from app.schemas.maintenance import MaintenanceIn


def list_for_aquarium(db: Session, aquarium_id: int, limit: int, offset: int) -> list[MaintenanceRecord]:
    """Записи журналу акваріума, найновіші спочатку."""
    query = (
        select(MaintenanceRecord)
        .where(MaintenanceRecord.aquarium_id == aquarium_id)
        .order_by(MaintenanceRecord.performed_at.desc(), MaintenanceRecord.id.desc())
    )
    return list(db.scalars(query.limit(limit).offset(offset)))


def get_owned(db: Session, record_id: int, owner_id: int) -> MaintenanceRecord | None:
    """Запис за id, лише якщо акваріум належить користувачу."""
    query = (
        select(MaintenanceRecord)
        .join(MaintenanceRecord.aquarium)
        .where(MaintenanceRecord.id == record_id, Aquarium.owner_id == owner_id)
    )
    return db.scalar(query)


def create(db: Session, aquarium_id: int, data: MaintenanceIn) -> MaintenanceRecord:
    """Додає запис до журналу обслуговування."""
    record = MaintenanceRecord(aquarium_id=aquarium_id, **data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update(db: Session, record: MaintenanceRecord, data: MaintenanceIn) -> MaintenanceRecord:
    """Повністю замінює тип, час і примітку запису."""
    for name, value in data.model_dump().items():
        setattr(record, name, value)
    db.commit()
    db.refresh(record)
    return record


def set_photo(db: Session, record: MaintenanceRecord, photo_path: str) -> MaintenanceRecord:
    """Зберігає шлях до фото запису."""
    old = record.photo_path
    record.photo_path = photo_path
    db.commit()
    delete_photos([old])
    db.refresh(record)
    return record


def delete(db: Session, record: MaintenanceRecord) -> None:
    """Видаляє запис журналу і його фото."""
    photo = record.photo_path
    db.delete(record)
    db.commit()
    delete_photos([photo])

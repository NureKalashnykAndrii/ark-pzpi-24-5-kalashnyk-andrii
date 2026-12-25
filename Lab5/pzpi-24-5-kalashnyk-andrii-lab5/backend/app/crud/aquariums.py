"""CRUD для акваріумів."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.media import delete_photos
from app.models import Aquarium, MaintenanceRecord
from app.schemas.aquarium import AquariumCreate, AquariumUpdate
from app.security import generate_qr_token


def list_for_owner(db: Session, owner_id: int, limit: int, offset: int) -> list[Aquarium]:
    """Акваріуми користувача, впорядковані за id."""
    query = select(Aquarium).where(Aquarium.owner_id == owner_id).order_by(Aquarium.id)
    return list(db.scalars(query.limit(limit).offset(offset)))


def get_owned(db: Session, aquarium_id: int, owner_id: int) -> Aquarium | None:
    """Акваріум за id (разом із профілем і вузлом), лише якщо він належить користувачу."""
    query = (
        select(Aquarium)
        .where(Aquarium.id == aquarium_id, Aquarium.owner_id == owner_id)
        .options(selectinload(Aquarium.profile), selectinload(Aquarium.device))
    )
    return db.scalar(query)


def get_by_qr(db: Session, qr_token: str, owner_id: int) -> Aquarium | None:
    """Акваріум користувача за токеном із QR-коду."""
    query = (
        select(Aquarium)
        .where(Aquarium.qr_token == qr_token, Aquarium.owner_id == owner_id)
        .options(selectinload(Aquarium.profile), selectinload(Aquarium.device))
    )
    return db.scalar(query)


def create(db: Session, owner_id: int, data: AquariumCreate) -> Aquarium:
    """Створює акваріум і генерує для нього унікальний qr_token."""
    aquarium = Aquarium(owner_id=owner_id, qr_token=generate_qr_token(), **data.model_dump())
    db.add(aquarium)
    db.commit()
    db.refresh(aquarium)
    return aquarium


def update(db: Session, aquarium: Aquarium, data: AquariumUpdate) -> Aquarium:
    """Змінює лише ті поля, які передав клієнт."""
    for name, value in data.model_dump(exclude_unset=True).items():
        if value is None and name != "profile_id":
            continue  # обов'язкові поля не можна обнулити
        setattr(aquarium, name, value)
    db.commit()
    db.refresh(aquarium)
    return aquarium


def set_photo(db: Session, aquarium: Aquarium, photo_path: str) -> Aquarium:
    """Зберігає шлях до фото акваріума."""
    old = aquarium.photo_path
    aquarium.photo_path = photo_path
    db.commit()
    delete_photos([old])
    db.refresh(aquarium)
    return aquarium


def delete(db: Session, aquarium: Aquarium) -> None:
    """Видаляє акваріум; вузол, показання, події та журнал видаляються каскадом, файли фото - після них."""
    records = select(MaintenanceRecord.photo_path).where(MaintenanceRecord.aquarium_id == aquarium.id)
    photos = [aquarium.photo_path, *db.scalars(records)]
    db.delete(aquarium)
    db.commit()
    delete_photos(photos)

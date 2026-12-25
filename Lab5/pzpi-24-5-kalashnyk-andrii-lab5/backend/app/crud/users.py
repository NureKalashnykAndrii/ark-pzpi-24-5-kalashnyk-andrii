"""CRUD для користувачів."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.media import delete_photos
from app.models import Aquarium, MaintenanceRecord, User
from app.schemas.user import UserRegister, UserUpdate
from app.security import hash_password, verify_password


def get_by_email(db: Session, email: str) -> User | None:
    """Шукає користувача за email (без урахування регістру)."""
    return db.scalar(select(User).where(User.email == email.lower()))


def create(db: Session, data: UserRegister, role: str = "user") -> User:
    """Створює користувача: email у нижньому регістрі, пароль - лише хеш, фіксує час згоди."""
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=role,
        consent_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    """Повертає користувача, якщо email і пароль правильні, інакше None."""
    user = get_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def update(db: Session, user: User, data: UserUpdate) -> User:
    """Оновлює профіль. Пароль змінюється тільки після перевірки поточного (ValueError, якщо невірний)."""
    fields = data.model_dump(exclude_unset=True, exclude={"current_password", "new_password"})
    for name, value in fields.items():
        if value is not None:
            setattr(user, name, value)
    if data.new_password is not None:
        if not verify_password(data.current_password or "", user.password_hash):
            raise ValueError("Невірний поточний пароль")
        user.password_hash = hash_password(data.new_password)
    db.commit()
    db.refresh(user)
    return user


def delete(db: Session, user: User) -> None:
    """Видаляє користувача; профілі, акваріуми та всі їхні дані видаляє каскад у БД, файли фото - ця функція."""
    records = select(MaintenanceRecord.photo_path).join(MaintenanceRecord.aquarium).where(Aquarium.owner_id == user.id)
    photos = [*db.scalars(select(Aquarium.photo_path).where(Aquarium.owner_id == user.id)), *db.scalars(records)]
    db.delete(user)
    db.commit()
    delete_photos(photos)

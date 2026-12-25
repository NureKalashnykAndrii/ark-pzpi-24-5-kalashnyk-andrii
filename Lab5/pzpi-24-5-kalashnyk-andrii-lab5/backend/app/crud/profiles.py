"""CRUD для профілів допустимих меж."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LimitProfile
from app.schemas.profile import ProfileIn


def list_for_owner(db: Session, owner_id: int, limit: int, offset: int) -> list[LimitProfile]:
    """Профілі користувача, впорядковані за id."""
    query = select(LimitProfile).where(LimitProfile.owner_id == owner_id).order_by(LimitProfile.id)
    return list(db.scalars(query.limit(limit).offset(offset)))


def get_owned(db: Session, profile_id: int, owner_id: int) -> LimitProfile | None:
    """Профіль за id, лише якщо він належить користувачу."""
    return db.scalar(select(LimitProfile).where(LimitProfile.id == profile_id, LimitProfile.owner_id == owner_id))


def create(db: Session, owner_id: int, data: ProfileIn) -> LimitProfile:
    """Створює профіль меж (IntegrityError, якщо назва вже зайнята)."""
    profile = LimitProfile(owner_id=owner_id, **data.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def update(db: Session, profile: LimitProfile, data: ProfileIn) -> LimitProfile:
    """Повністю замінює поля профілю."""
    for name, value in data.model_dump().items():
        setattr(profile, name, value)
    db.commit()
    db.refresh(profile)
    return profile


def delete(db: Session, profile: LimitProfile) -> None:
    """Видаляє профіль; в акваріумах profile_id стає NULL (ON DELETE SET NULL)."""
    db.delete(profile)
    db.commit()

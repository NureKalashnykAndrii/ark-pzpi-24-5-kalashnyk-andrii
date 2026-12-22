"""Залежності FastAPI: поточний користувач (JWT), адміністратор, поточний пристрій (X-Device-Key), пагінація."""
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Device, User
from app.security import decode_access_token, hash_device_key

# tokenUrl потрібен Swagger UI для кнопки «Authorize»
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Повертає користувача за JWT із заголовка Authorization або відповідає 401."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Недійсний або прострочений токен",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = decode_access_token(token)
    if user_id is None:
        raise credentials_error
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_error
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Пропускає лише адміністратора; іншим користувачам — 403 (існування адмін-API не є таємницею)."""
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Потрібні права адміністратора")
    return user


def get_current_device(
    x_device_key: str = Header(..., description="Секретний ключ вимірювального вузла"),
    db: Session = Depends(get_db),
) -> Device:
    """Повертає активний пристрій за ключем із заголовка X-Device-Key або відповідає 401."""
    device = db.scalar(select(Device).where(Device.api_key_hash == hash_device_key(x_device_key)))
    if device is None or not device.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Невірний ключ або пристрій неактивний")
    return device


@dataclass
class Pagination:
    """Параметри пагінації списків."""

    limit: int
    offset: int


def pagination(
    limit: int = Query(50, ge=1, le=200, description="Кількість записів (1–200)"),
    offset: int = Query(0, ge=0, description="Скільки записів пропустити"),
) -> Pagination:
    """Залежність: читає limit і offset із параметрів запиту."""
    return Pagination(limit=limit, offset=offset)


def not_found(what: str = "Ресурс") -> HTTPException:
    """Помилка 404. Чужі ресурси теж дають 404, щоб не розкривати їх існування."""
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} не знайдено")

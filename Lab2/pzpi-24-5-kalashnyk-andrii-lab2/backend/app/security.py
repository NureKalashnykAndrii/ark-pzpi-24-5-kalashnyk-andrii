"""Безпека: хешування паролів (bcrypt), JWT-токени користувачів, ключі пристроїв, QR-токени."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


def _password_bytes(password: str) -> bytes:
    """bcrypt працює максимум із 72 байтами пароля — довші обрізаємо однаково при хешуванні й перевірці."""
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    """Повертає bcrypt-хеш пароля для збереження в users.password_hash."""
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Перевіряє, чи відповідає пароль збереженому хешу."""
    return bcrypt.checkpw(_password_bytes(password), password_hash.encode("ascii"))


def create_access_token(user_id: int) -> str:
    """Створює JWT (HS256) з id користувача в полі sub і терміном дії з налаштувань (24 год)."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int | None:
    """Перевіряє підпис і термін дії JWT. Повертає id користувача або None, якщо токен недійсний."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def generate_device_key() -> str:
    """Генерує секретний ключ пристрою (показується користувачу лише один раз)."""
    return secrets.token_urlsafe(32)


def hash_device_key(key: str) -> str:
    """SHA-256 від ключа пристрою — саме він зберігається в devices.api_key_hash."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def generate_qr_token() -> str:
    """Генерує токен для QR-коду акваріума (32 hex-символи)."""
    return secrets.token_hex(16)

"""Читання системних параметрів (таблиця system_settings)."""
from sqlalchemy.orm import Session

from app.models import SystemSetting


def get_int(db: Session, key: str, default: int) -> int:
    """Повертає цілочисловий параметр або значення за замовчуванням, якщо його немає."""
    setting = db.get(SystemSetting, key)
    try:
        return int(setting.value) if setting else default
    except ValueError:
        return default

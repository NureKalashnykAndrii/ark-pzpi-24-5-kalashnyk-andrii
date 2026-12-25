"""Системні параметри: реєстр відомих ключів, читання зі значенням за замовчуванням, зміна з перевіркою."""
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SystemSetting, User
from app.services.errors import InvalidValue, NotFound


@dataclass(frozen=True)
class SettingSpec:
    """Опис параметра: допустимий діапазон, значення за замовчуванням і пояснення."""

    default: int
    min: int
    max: int
    description: str


REGISTRY: dict[str, SettingSpec] = {
    "default_interval_s": SettingSpec(60, 10, 3600, "Період вимірювань нового вузла, с"),
    "raw_retention_days": SettingSpec(90, 7, 3650, "Скільки днів зберігати сирі показання"),
    "calibration_interval_days": SettingSpec(30, 1, 365, "Інтервал між калібруваннями датчиків, діб"),
    "llm_daily_limit": SettingSpec(50, 0, 10000, "Максимум звернень до мовної моделі за добу"),
    "rule_consecutive": SettingSpec(3, 1, 20, "Скільки показань поспіль поза межами створюють подію"),
    "fault_consecutive": SettingSpec(3, 1, 20, "Скільки недостовірних показань поспіль — несправність датчика"),
    "notify_repeat_min": SettingSpec(15, 1, 1440, "Через скільки хвилин повторювати непідтверджене сповіщення"),
    "comparison_window_h": SettingSpec(24, 1, 168, "Вікно порівняння «до/після» обслуговування, год"),
    "backup_keep": SettingSpec(7, 1, 100, "Скільки останніх резервних копій зберігати"),
}


def get_int(db: Session, key: str) -> int:
    """Значення параметра з БД; якщо його немає або воно зіпсоване - значення за замовчуванням."""
    spec = REGISTRY[key]
    row = db.get(SystemSetting, key)
    try:
        value = int(row.value) if row else spec.default
    except ValueError:
        return spec.default
    return value if spec.min <= value <= spec.max else spec.default


def list_all(db: Session) -> list[dict]:
    """Усі відомі параметри: значення, межі, опис, хто і коли змінював."""
    rows = {s.key: s for s in db.scalars(select(SystemSetting))}
    emails = dict(db.execute(select(User.id, User.email)).all())
    result = []
    for key, spec in REGISTRY.items():
        row = rows.get(key)
        result.append(
            {
                "key": key,
                "value": get_int(db, key),
                "default": spec.default,
                "min": spec.min,
                "max": spec.max,
                "description": spec.description,
                "updated_at": row.updated_at if row else None,
                "updated_by": row.updated_by if row else None,
                "updated_by_email": emails.get(row.updated_by) if row and row.updated_by else None,
            }
        )
    return result


def set_value(db: Session, key: str, value: int, user_id: int) -> SystemSetting:
    """Змінює параметр (без commit). Невідомий ключ - NotFound, значення поза межами - InvalidValue."""
    spec = REGISTRY.get(key)
    if spec is None:
        raise NotFound(f"Параметр {key} не знайдено")
    if not spec.min <= value <= spec.max:
        raise InvalidValue(f"Значення {key} має бути від {spec.min} до {spec.max}")
    row = db.get(SystemSetting, key)
    if row is None:
        row = SystemSetting(key=key, value=str(value))
        db.add(row)
    row.value = str(value)
    row.updated_at = datetime.now(timezone.utc)
    row.updated_by = user_id
    return row

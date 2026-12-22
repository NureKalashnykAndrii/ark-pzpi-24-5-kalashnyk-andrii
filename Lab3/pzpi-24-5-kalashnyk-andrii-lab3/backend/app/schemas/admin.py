"""Схеми адміністративного API."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.device import DeviceOut


class AdminUserUpdate(BaseModel):
    """Зміна ролі або блокування користувача."""

    role: Literal["user", "admin"] | None = None
    is_active: bool | None = Field(None, description="false — заблокувати (не зможе увійти), true — розблокувати")

    model_config = ConfigDict(json_schema_extra={"examples": [{"is_active": False}]})


class AdminDeviceOut(BaseModel):
    """Вузол з власником, акваріумом і станом зв'язку."""

    id: int
    name: str
    aquarium_id: int
    aquarium_name: str
    owner_id: int
    owner_email: str
    firmware_version: str | None
    interval_s: int
    last_seen_at: datetime | None
    is_active: bool
    online: bool = Field(description="Виходив на зв'язок не пізніше ніж 3 × interval_s тому")


class RotatedKey(DeviceOut):
    """Вузол з новим ключем (показується лише один раз)."""

    api_key: str


class SettingOut(BaseModel):
    """Системний параметр з описом і допустимими межами."""

    key: str
    value: int
    default: int
    min: int
    max: int
    description: str
    updated_at: datetime | None
    updated_by: int | None
    updated_by_email: str | None


class SettingIn(BaseModel):
    """Нове значення параметра."""

    value: int

    model_config = ConfigDict(json_schema_extra={"examples": [{"value": 5}]})


class AuditOut(BaseModel):
    """Запис журналу аудиту."""

    id: int
    user_id: int | None
    user_email: str | None
    action: str
    details: str | None
    created_at: datetime


class StatsOut(BaseModel):
    """Стан системи."""

    users_total: int
    users_active: int
    aquariums: int
    devices_total: int
    devices_online: int
    devices_offline: int
    open_events: dict[str, int]
    measurements_24h: int
    llm_calls_today: int
    server_time: datetime


class BackupOut(BaseModel):
    """Файл резервної копії."""

    name: str
    size_bytes: int
    modified_at: datetime


class BackupCreated(BackupOut):
    """Нова копія і список видалених старих копій."""

    removed: list[str]


class RestoreOut(BaseModel):
    """Результат відновлення: скільки рядків повернуто в кожну таблицю."""

    name: str
    restored_rows: dict[str, int]


class TlsOut(BaseModel):
    """Стан сертифіката TLS сервера."""

    cert_file: str
    subject: str
    issuer: str
    self_signed: bool
    not_before: datetime
    not_after: datetime
    days_left: int
    warning: bool = Field(description="true — до закінчення менше 30 днів")


class JobResult(BaseModel):
    """Результат ручного запуску фонової задачі."""

    job: str
    result: dict

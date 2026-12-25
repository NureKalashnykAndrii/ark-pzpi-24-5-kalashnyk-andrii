"""Схеми вимірювального вузла (ESP32)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DeviceCreate(BaseModel):
    """Створення вузла для акваріума."""

    aquarium_id: int
    name: str = Field(min_length=1, max_length=100)
    interval_s: int | None = Field(
        None, ge=10, le=3600, description="Період вимірювань, с (якщо не вказано — системний параметр default_interval_s)"
    )

    model_config = ConfigDict(json_schema_extra={"examples": [{"aquarium_id": 1, "name": "ESP32 вітальня", "interval_s": 60}]})


class DeviceUpdate(BaseModel):
    """Зміна вузла: усі поля необов'язкові."""

    name: str | None = Field(None, min_length=1, max_length=100)
    interval_s: int | None = Field(None, ge=10, le=3600)
    is_active: bool | None = None

    model_config = ConfigDict(json_schema_extra={"examples": [{"interval_s": 30, "is_active": True}]})


class DeviceOut(BaseModel):
    """Вузол у відповідях API (без ключа)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    aquarium_id: int
    name: str
    firmware_version: str | None
    interval_s: int
    last_seen_at: datetime | None
    is_active: bool
    created_at: datetime


class DeviceCreated(DeviceOut):
    """Відповідь на створення вузла: містить ключ, який більше ніде не показується."""

    api_key: str = Field(description="Ключ для заголовка X-Device-Key. Збережіть його — повторно не показується")


class LatestReading(BaseModel):
    """Останнє показання вузла за одним параметром."""

    metric: str
    value: float
    raw_value: float | None
    measured_at: datetime

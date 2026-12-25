"""Схеми показань датчиків і протоколу пристрою."""
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Metric = Literal["temperature", "ph", "level", "leak"]


class ReadingIn(BaseModel):
    """Одне показання від ESP32."""

    metric: Metric
    value: float = Field(ge=-99999.999, le=99999.999, description="Значення після калібрування (leak: 0 або 1)")
    raw_value: float | None = Field(None, ge=-99999.999, le=99999.999, description="Сире значення до калібрування")
    measured_at: AwareDatetime = Field(description="Час вимірювання на пристрої (з часовим поясом)")

    @model_validator(mode="after")
    def leak_is_binary(self) -> "ReadingIn":
        """Датчик протікання передає лише 0 (сухо) або 1 (протікання)."""
        if self.metric == "leak" and self.value not in (0, 1):
            raise ValueError("Для leak допустимі лише значення 0 або 1")
        return self


class MeasurementBatch(BaseModel):
    """Пакет показань від пристрою (до 500 штук - буфер після втрати зв'язку)."""

    firmware_version: str | None = Field(None, max_length=20)
    readings: list[ReadingIn] = Field(min_length=1, max_length=500)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "firmware_version": "1.0.0",
                    "readings": [
                        {"metric": "temperature", "value": 25.4, "raw_value": 25.1, "measured_at": "2026-12-05T10:00:00Z"},
                        {"metric": "ph", "value": 7.12, "raw_value": 7.27, "measured_at": "2026-12-05T10:00:00Z"},
                        {"metric": "level", "value": 96.0, "measured_at": "2026-12-05T10:00:00Z"},
                        {"metric": "leak", "value": 0, "measured_at": "2026-12-05T10:00:00Z"},
                    ],
                }
            ]
        }
    )


class BatchResult(BaseModel):
    """Результат прийому пакета: скільки збережено, скільки відкинуто як дублікати, скільки створено подій."""

    accepted: int
    duplicates: int
    events_created: int


class MeasurementOut(BaseModel):
    """Показання у відповідях API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int | None
    aquarium_id: int
    metric: str
    value: float
    raw_value: float | None
    quality: str
    measured_at: datetime
    received_at: datetime


class AggregateOut(BaseModel):
    """Агрегат показань за годину або добу."""

    model_config = ConfigDict(from_attributes=True)

    metric: str
    period: str
    bucket_start: datetime = Field(description="Початок години/доби (UTC)")
    min_value: float
    max_value: float
    avg_value: float
    count: int


class LimitsOut(BaseModel):
    """Межі профілю для конфігурації пристрою."""

    model_config = ConfigDict(from_attributes=True)

    temp_min: float
    temp_max: float
    ph_min: float
    ph_max: float
    level_min: float
    level_max: float


class Coefficients(BaseModel):
    """Коефіцієнти калібрування для одного параметра."""

    slope: float
    offset: float
    performed_at: datetime


class DeviceConfig(BaseModel):
    """Конфігурація, яку ESP32 отримує з сервера."""

    device_id: int
    aquarium_id: int
    interval_s: int
    limits: LimitsOut | None = Field(description="Межі профілю акваріума або null")
    calibrations: dict[str, Coefficients | None] = Field(description="Останнє калібрування для ph і temperature")
    server_time: datetime

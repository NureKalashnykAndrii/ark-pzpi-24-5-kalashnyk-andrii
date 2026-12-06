"""Схеми профілю допустимих меж."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProfileIn(BaseModel):
    """Дані профілю меж для створення та повної заміни (PUT)."""

    name: str = Field(min_length=1, max_length=100)
    temp_min: float = Field(ge=-99.9, le=999.9, description="°C")
    temp_max: float = Field(ge=-99.9, le=999.9, description="°C")
    ph_min: float = Field(ge=0, le=14)
    ph_max: float = Field(ge=0, le=14)
    level_min: float = Field(ge=0, le=100, description="% від номінального рівня")
    level_max: float = Field(ge=0, le=100, description="% від номінального рівня")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "Тропічний прісний",
                    "temp_min": 24.0,
                    "temp_max": 27.0,
                    "ph_min": 6.5,
                    "ph_max": 7.5,
                    "level_min": 85.0,
                    "level_max": 100.0,
                }
            ]
        }
    )

    @model_validator(mode="after")
    def check_ranges(self) -> "ProfileIn":
        """Нижня межа кожного параметра має бути меншою за верхню."""
        for param in ("temp", "ph", "level"):
            if getattr(self, f"{param}_min") >= getattr(self, f"{param}_max"):
                raise ValueError(f"{param}_min має бути меншим за {param}_max")
        return self


class ProfileOut(ProfileIn):
    """Профіль меж у відповідях API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    created_at: datetime

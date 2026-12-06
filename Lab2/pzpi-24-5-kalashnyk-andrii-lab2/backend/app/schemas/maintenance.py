"""Схеми журналу обслуговування."""
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class MaintenanceIn(BaseModel):
    """Запис обслуговування для створення та повної заміни (PUT)."""

    type: Literal["water_change", "filter_cleaning", "other"]
    performed_at: AwareDatetime
    note: str | None = Field(None, max_length=2000)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"type": "water_change", "performed_at": "2026-12-04T18:00:00Z", "note": "Підміна 25% води"}]
        }
    )


class MaintenanceOut(BaseModel):
    """Запис обслуговування у відповідях API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    aquarium_id: int
    type: str
    performed_at: datetime
    note: str | None
    photo_path: str | None
    llm_summary: str | None
    created_at: datetime

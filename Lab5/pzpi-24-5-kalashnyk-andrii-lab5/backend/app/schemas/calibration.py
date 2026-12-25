"""Схеми калібрування датчиків."""
from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class CalibrationCreate(BaseModel):
    """Нове калібрування за однією (ref1/raw1) або двома точками."""

    metric: Literal["ph", "temperature"]
    ref1: float = Field(ge=-99.999, le=999.999, description="Еталонне значення, напр. pH 7.00")
    raw1: float = Field(ge=-99999.999, le=99999.999, description="Сире показання датчика в еталоні")
    ref2: float | None = Field(None, ge=-99.999, le=999.999)
    raw2: float | None = Field(None, ge=-99999.999, le=99999.999)
    performed_at: AwareDatetime | None = Field(None, description="Час калібрування (за замовчуванням — зараз)")

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"metric": "ph", "ref1": 7.0, "raw1": 7.15, "ref2": 4.0, "raw2": 4.12}]}
    )

    @model_validator(mode="after")
    def check_points(self) -> "CalibrationCreate":
        """Друга точка задається повністю або не задається; сирі значення точок мають відрізнятися."""
        if (self.ref2 is None) != (self.raw2 is None):
            raise ValueError("ref2 і raw2 задаються разом")
        if self.raw2 is not None and self.raw2 == self.raw1:
            raise ValueError("raw1 і raw2 не можуть бути однаковими")
        return self


class CalibrationOut(BaseModel):
    """Калібрування з обчисленими коефіцієнтами."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int
    metric: str
    ref1: float
    raw1: float
    ref2: float | None
    raw2: float | None
    performed_at: datetime
    slope: float = Field(description="Нахил: значення = slope * raw + offset")
    offset: float
    next_due_at: datetime = Field(description="Коли потрібне наступне калібрування")


class CalibrationDue(BaseModel):
    """Стан калібрування одного датчика вузла."""

    device_id: int
    device_name: str
    aquarium_id: int
    aquarium_name: str
    metric: str
    last_calibrated_at: datetime | None
    next_due_at: datetime | None = Field(description="null — датчик ще жодного разу не калібрували")
    overdue: bool

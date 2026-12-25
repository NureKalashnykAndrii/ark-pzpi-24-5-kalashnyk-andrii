"""Схеми акваріума."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.device import DeviceOut
from app.schemas.measurement import LimitsOut
from app.schemas.profile import ProfileOut


class AquariumCreate(BaseModel):
    """Створення акваріума. qr_token генерує сервер."""

    name: str = Field(min_length=1, max_length=100)
    volume_l: float = Field(gt=0, lt=1_000_000, description="Об'єм, л")
    water_type: Literal["fresh", "marine"]
    profile_id: int | None = Field(None, description="Профіль меж (має належати вам)")

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"name": "Прісний 120", "volume_l": 120, "water_type": "fresh", "profile_id": 1}]}
    )


class AquariumUpdate(BaseModel):
    """Зміна акваріума: передавайте лише поля, які треба змінити. profile_id = null знімає профіль."""

    name: str | None = Field(None, min_length=1, max_length=100)
    volume_l: float | None = Field(None, gt=0, lt=1_000_000)
    water_type: Literal["fresh", "marine"] | None = None
    profile_id: int | None = None

    model_config = ConfigDict(json_schema_extra={"examples": [{"name": "Прісний 120 (вітальня)", "profile_id": None}]})


class AquariumOut(BaseModel):
    """Акваріум у списках."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    profile_id: int | None
    name: str
    volume_l: float
    water_type: str
    photo_path: str | None = Field(description="Шлях до фото відносно /media/")
    qr_token: str
    created_at: datetime


class AquariumDetail(AquariumOut):
    """Один акваріум разом із профілем меж і вузлом (якщо є)."""

    profile: ProfileOut | None
    device: DeviceOut | None


class OverviewDevice(BaseModel):
    """Вузол на картці акваріума."""

    id: int
    name: str
    online: bool = Field(description="Активний і виходив на зв'язок не пізніше ніж 3 × interval_s тому")
    last_seen_at: datetime | None
    interval_s: int


class OverviewReading(BaseModel):
    """Останнє показання одного параметра."""

    model_config = ConfigDict(from_attributes=True)

    value: float
    raw_value: float | None
    quality: str
    measured_at: datetime


class AquariumOverview(AquariumOut):
    """Картка акваріума: усе потрібне для списку одним запитом."""

    limits: LimitsOut | None = Field(description="Межі профілю або null")
    device: OverviewDevice | None
    readings: dict[str, OverviewReading] = Field(description="Останні показання за параметрами")
    open_events: int = Field(description="Скільки подій не усунено")
    state: Literal["leak", "fault", "deviation", "offline", "no_device", "normal"]

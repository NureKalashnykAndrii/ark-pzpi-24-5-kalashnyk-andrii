"""Схеми подій."""
from datetime import datetime

from pydantic import BaseModel


class EventOut(BaseModel):
    """Подія разом із даними показання, що її спричинило."""

    id: int
    measurement_id: int
    type: str
    status: str
    created_at: datetime
    last_notified_at: datetime | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    metric: str
    value: float
    measured_at: datetime


class UserEventOut(EventOut):
    """Подія у спільному списку: видно, якого акваріума вона стосується."""

    aquarium_id: int
    aquarium_name: str

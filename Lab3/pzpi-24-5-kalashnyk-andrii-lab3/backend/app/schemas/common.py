"""Спільні схеми."""
from pydantic import BaseModel


class HealthOut(BaseModel):
    """Стан сервера і зв'язку з БД."""

    status: str
    database: str

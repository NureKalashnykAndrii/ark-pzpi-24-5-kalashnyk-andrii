"""Схеми користувача: реєстрація, профіль, оновлення, токен."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class UserRegister(BaseModel):
    """Дані для реєстрації нового користувача."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=72, description="Пароль, щонайменше 8 символів")
    full_name: str = Field(min_length=1, max_length=100)
    consent: bool = Field(description="Згода на обробку персональних даних (має бути true)")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"email": "andrii@example.com", "password": "Secret123", "full_name": "Андрій Калашник", "consent": True}
            ]
        }
    )

    @field_validator("consent")
    @classmethod
    def consent_required(cls, value: bool) -> bool:
        """Без згоди на обробку даних реєстрація неможлива (GDPR)."""
        if not value:
            raise ValueError("Потрібна згода на обробку персональних даних")
        return value


class UserUpdate(BaseModel):
    """Зміна власного профілю. Усі поля необов'язкові; для зміни пароля потрібен поточний пароль."""

    full_name: str | None = Field(None, min_length=1, max_length=100)
    locale: Literal["uk", "en"] | None = None
    unit_system: Literal["metric", "imperial"] | None = None
    timezone: str | None = Field(None, min_length=1, max_length=64, examples=["Europe/Kyiv"])
    current_password: str | None = None
    new_password: str | None = Field(None, min_length=8, max_length=72)

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"full_name": "Андрій К.", "locale": "en", "unit_system": "metric"}]}
    )

    @model_validator(mode="after")
    def password_change_needs_current(self) -> "UserUpdate":
        """Новий пароль приймається лише разом із поточним."""
        if self.new_password is not None and not self.current_password:
            raise ValueError("Для зміни пароля вкажіть current_password")
        return self


class UserOut(BaseModel):
    """Профіль користувача у відповідях API (без хеша пароля)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    locale: str
    unit_system: str
    timezone: str
    is_active: bool
    consent_at: datetime
    created_at: datetime


class Token(BaseModel):
    """Відповідь на вхід: JWT-токен доступу."""

    access_token: str
    token_type: str = "bearer"

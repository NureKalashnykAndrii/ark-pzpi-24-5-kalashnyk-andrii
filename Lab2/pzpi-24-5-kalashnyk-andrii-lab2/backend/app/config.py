"""Налаштування застосунку, що читаються з файлу backend/.env (pydantic-settings)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Папка backend/ — від неї рахуються відносні шляхи (.env, media)
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Усі параметри сервера. Значення за замовчуванням підходять для локальної розробки."""

    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://aquastar:aquastar@127.0.0.1:5432/aquastar"
    test_database_url: str = "postgresql+psycopg://aquastar:aquastar@127.0.0.1:5432/aquastar_test"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 години

    cors_origins: str = "http://localhost:5173"
    media_dir: str = "media"
    max_photo_bytes: int = 5 * 1024 * 1024  # 5 МБ

    @property
    def cors_origin_list(self) -> list[str]:
        """Список дозволених джерел CORS (у .env записані через кому)."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def media_path(self) -> Path:
        """Абсолютний шлях до папки з фото."""
        path = Path(self.media_dir)
        return path if path.is_absolute() else BASE_DIR / path


settings = Settings()

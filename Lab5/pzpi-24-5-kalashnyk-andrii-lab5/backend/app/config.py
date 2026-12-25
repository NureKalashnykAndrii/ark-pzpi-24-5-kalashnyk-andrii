"""Налаштування застосунку, що читаються з файлу backend/.env (pydantic-settings)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Папка backend/ - від неї рахуються відносні шляхи (.env, media)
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

    # Фонові задачі (повтор сповіщень, агрегати, зведення, очищення, резервні копії)
    scheduler_enabled: bool = True

    # Текстові зведення Google Gemini; без ключа зведення будується шаблоном
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    # Запасні моделі через кому - пробуються по черзі, коли основна перевантажена (503/429/таймаут)
    gemini_fallback_models: str = ""
    gemini_timeout_s: float = 30.0  # таймаут одного запиту

    # Резервні копії та сертифікат TLS (відносні шляхи рахуються від backend/)
    backup_dir: str = "backups"
    tls_cert_file: str = "certs/server.crt"
    tls_key_file: str = "certs/server.key"

    @property
    def cors_origin_list(self) -> list[str]:
        """Список дозволених джерел CORS (у .env записані через кому)."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def media_path(self) -> Path:
        """Абсолютний шлях до папки з фото."""
        path = Path(self.media_dir)
        return path if path.is_absolute() else BASE_DIR / path


    def resolve(self, value: str) -> Path:
        """Абсолютний шлях: відносні шляхи рахуються від папки backend/."""
        path = Path(value)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def backup_path(self) -> Path:
        """Папка з резервними копіями."""
        return self.resolve(self.backup_dir)


settings = Settings()

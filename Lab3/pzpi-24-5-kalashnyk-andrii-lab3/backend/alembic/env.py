"""Середовище Alembic: підключення до БД і метадані моделей для міграцій."""
from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401  (імпорт реєструє всі таблиці в Base.metadata)
from app.config import settings
from app.database import Base, make_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Тести можуть передати іншу адресу БД через config.attributes["database_url"]
DATABASE_URL = config.attributes.get("database_url") or settings.database_url


def run_migrations_offline() -> None:
    """Генерація SQL без підключення до БД (alembic upgrade head --sql)."""
    context.configure(url=DATABASE_URL, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Застосування міграцій до реальної БД."""
    connectable = make_engine(DATABASE_URL)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

"""Підключення до PostgreSQL: engine, фабрика сесій, базовий клас моделей, залежність get_db."""
from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# Єдині правила іменування обмежень — щоб Alembic створював передбачувані назви
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Базовий клас для всіх ORM-моделей."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def make_engine(url: str):
    """Створює engine; сесія БД завжди працює в часовому поясі UTC."""
    return create_engine(url, pool_pre_ping=True, connect_args={"options": "-c timezone=utc"})


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Залежність FastAPI: відкриває сесію БД на час запиту і закриває її після."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

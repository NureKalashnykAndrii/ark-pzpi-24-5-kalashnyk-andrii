"""Спільні фікстури тестів: окрема БД aquastar_test, клієнт API, користувачі, пристрої."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.config import BASE_DIR, settings
from app.database import get_db, make_engine
from app.main import app

engine = make_engine(settings.test_database_url)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

# Від дочірніх таблиць до батьківських (через зовнішні ключі); system_settings не чіпаємо
TABLES = [
    "events", "measurements", "calibrations", "maintenance_records",
    "devices", "aquariums", "limit_profiles", "audit_log", "users",
]


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Перед усіма тестами накочує міграції Alembic на тестову БД (з нуля)."""
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.attributes["database_url"] = settings.test_database_url
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    """Перед кожним тестом очищає таблиці, щоб тести не впливали один на одного.

    DELETE замість TRUNCATE: на малих таблицях він миттєвий, а TRUNCATE у Docker на Windows триває секунди.
    """
    with engine.begin() as conn:
        conn.execute(text("UPDATE system_settings SET updated_by = NULL"))
        for table in TABLES:
            conn.execute(text(f"DELETE FROM {table}"))
    yield


@pytest.fixture
def db():
    """Сесія тестової БД — щоб перевіряти, що саме записав API."""
    session = TestingSession()
    yield session
    session.close()


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Клієнт API, який працює з тестовою БД; фото зберігаються у тимчасову папку."""
    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, password: str = "Password1") -> dict:
    """Реєструє користувача і повертає заголовок Authorization."""
    response = client.post(
        "/api/auth/register", json={"email": email, "password": password, "full_name": "Тест", "consent": True}
    )
    assert response.status_code == 201, response.text
    response = client.post("/api/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth(client) -> dict:
    """Заголовок авторизації першого користувача."""
    return register_and_login(client, "owner@example.com")


@pytest.fixture
def other_auth(client) -> dict:
    """Заголовок авторизації іншого користувача (для перевірки доступу до чужого)."""
    return register_and_login(client, "other@example.com")


PROFILE = {"name": "Тропічний", "temp_min": 24, "temp_max": 27, "ph_min": 6.5, "ph_max": 7.5, "level_min": 85, "level_max": 100}


@pytest.fixture
def profile(client, auth) -> dict:
    """Профіль меж першого користувача."""
    response = client.post("/api/profiles", json=PROFILE, headers=auth)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def aquarium(client, auth, profile) -> dict:
    """Акваріум першого користувача з профілем."""
    body = {"name": "Прісний", "volume_l": 120, "water_type": "fresh", "profile_id": profile["id"]}
    response = client.post("/api/aquariums", json=body, headers=auth)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def device(client, auth, aquarium) -> dict:
    """Вузол на акваріумі; містить api_key."""
    response = client.post("/api/devices", json={"aquarium_id": aquarium["id"], "name": "ESP32"}, headers=auth)
    assert response.status_code == 201, response.text
    return response.json()

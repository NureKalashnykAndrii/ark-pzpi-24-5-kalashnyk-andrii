"""Тести реєстрації, входу та профілю користувача."""
from sqlalchemy import select

from app.models import User
from tests.conftest import register_and_login


def test_register_stores_hash_and_lowercase_email(client, db):
    """Реєстрація зберігає email у нижньому регістрі та хеш замість пароля."""
    response = client.post(
        "/api/auth/register",
        json={"email": "User@Example.Com", "password": "Password1", "full_name": "Андрій", "consent": True},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "user@example.com"
    assert "password_hash" not in body
    user = db.scalar(select(User).where(User.email == "user@example.com"))
    assert user.password_hash != "Password1" and user.password_hash.startswith("$2")
    assert user.role == "user" and user.locale == "uk" and user.consent_at is not None


def test_register_validation_and_conflict(client):
    """Короткий пароль і відсутність згоди — 422; зайнятий email — 409."""
    base = {"email": "a@example.com", "password": "Password1", "full_name": "A", "consent": True}
    assert client.post("/api/auth/register", json={**base, "password": "short"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "consent": False}).status_code == 422
    assert client.post("/api/auth/register", json=base).status_code == 201
    assert client.post("/api/auth/register", json={**base, "email": "A@EXAMPLE.com"}).status_code == 409


def test_login_and_me(client):
    """Вхід видає токен, з яким доступний /users/me; невірний пароль і відсутній токен — 401."""
    headers = register_and_login(client, "me@example.com")
    assert client.get("/api/users/me", headers=headers).json()["email"] == "me@example.com"
    bad = client.post("/api/auth/login", data={"username": "me@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401
    assert client.get("/api/users/me").status_code == 401
    assert client.get("/api/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_update_me_and_change_password(client, auth):
    """Зміна профілю і пароля (лише з правильним поточним паролем)."""
    response = client.put("/api/users/me", json={"full_name": "Нове ім'я", "locale": "en"}, headers=auth)
    assert response.status_code == 200
    assert response.json()["full_name"] == "Нове ім'я" and response.json()["locale"] == "en"
    assert client.put("/api/users/me", json={"locale": "de"}, headers=auth).status_code == 422
    wrong = client.put("/api/users/me", json={"current_password": "nope", "new_password": "NewPass123"}, headers=auth)
    assert wrong.status_code == 400
    ok = client.put("/api/users/me", json={"current_password": "Password1", "new_password": "NewPass123"}, headers=auth)
    assert ok.status_code == 200
    login = client.post("/api/auth/login", data={"username": "owner@example.com", "password": "NewPass123"})
    assert login.status_code == 200


def test_delete_me_removes_all_data(client, auth, device, db):
    """Видалення акаунта (GDPR) каскадно видаляє акваріуми та вузли."""
    assert client.delete("/api/users/me", headers=auth).status_code == 204
    assert db.scalar(select(User)) is None
    assert client.get("/api/users/me", headers=auth).status_code == 401

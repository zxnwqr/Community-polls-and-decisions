from datetime import datetime, timedelta, timezone

import jwt

from app.config import get_settings
from tests.conftest import register


def test_register_success(client):
    response = register(client, "alice")
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert body["email"] == "alice@example.com"
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_username_conflict(client):
    register(client, "alice")
    response = client.post(
        "/api/auth/register",
        json={"username": "Alice", "email": "other@example.com", "password": "password123"},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Username is already registered"


def test_register_invalid_input(client):
    response = client.post(
        "/api/auth/register", json={"username": "a", "email": "not-an-email", "password": "short"}
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, str)
    assert "username" in detail and "email" in detail and "password" in detail


def test_password_is_hashed_with_argon2(client, db):
    from app.models import User

    register(client, "alice")
    user = db.query(User).filter_by(username="alice").one()
    assert user.password_hash.startswith("$argon2")
    assert "password123" not in user.password_hash


def test_login_success(client):
    register(client, "alice")
    response = client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["username"] == "alice"


def test_login_wrong_password(client):
    register(client, "alice")
    response = client.post("/api/auth/login", json={"username": "alice", "password": "wrongpass1"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"


def test_me_with_valid_token(client, alice):
    response = client.get("/api/auth/me", headers=alice)
    assert response.status_code == 200
    assert response.json()["username"] == "alice"


def test_protected_request_without_token_rejected(client):
    assert client.get("/api/auth/me").status_code == 401
    response = client.post("/api/polls", json={"title": "abc", "options": ["a", "b"]})
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


def test_protected_request_with_invalid_token_rejected(client):
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.real.token"})
    assert response.status_code == 401


def test_expired_token_rejected(client, alice):
    settings = get_settings()
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_token_signed_with_other_key_rejected(client, alice):
    forged = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, "attacker-key", algorithm="HS256"
    )
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401

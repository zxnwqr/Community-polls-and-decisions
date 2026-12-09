"""Test setup: all tests run against a SEPARATE PostgreSQL database (TEST_DATABASE_URL).

The schema is dropped and rebuilt with the real Alembic migrations once per test
session, and every table is truncated before each test.
"""

import os
from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings

_settings = get_settings()
TEST_DATABASE_URL = _settings.test_database_url
if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL must be set (see .env.example) to run the tests")
if TEST_DATABASE_URL == _settings.database_url:
    raise RuntimeError("TEST_DATABASE_URL must point to a different database than DATABASE_URL")

# Point the application at the test database BEFORE app.database creates its engine.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
get_settings.cache_clear()

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


def alembic_config() -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    return config


@pytest.fixture(scope="session", autouse=True)
def database_schema():
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE votes, options, polls, users RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


# ---------- helpers ----------

def register(client: TestClient, username: str, password: str = "password123"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": password},
    )


def auth_headers(client: TestClient, username: str, password: str = "password123") -> dict:
    """Register (if needed) and log in a user, returning the Authorization header."""
    register(client, username, password)
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_poll(client: TestClient, headers: dict, **overrides) -> dict:
    payload = {"title": "Best lunch place", "description": "Vote for Friday", "options": ["Pizza", "Sushi", "Salad"]}
    payload.update(overrides)
    response = client.post("/api/polls", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def future(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


@pytest.fixture
def alice(client) -> dict:
    return auth_headers(client, "alice")


@pytest.fixture
def bob(client) -> dict:
    return auth_headers(client, "bob")

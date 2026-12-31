"""Shared pytest fixtures using an isolated SQLite database (or TEST_DATABASE_URL for PostgreSQL)."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

_tmp_db_file = Path(tempfile.gettempdir()) / "driveguard_test_suite.db"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp_db_file}")
os.environ["ENVIRONMENT"] = "testing"
os.environ["JWT_SECRET_KEY"] = "pytest_super_secret_key_min_32_characters_long!"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["SMTP_HOST"] = ""
os.environ["SMS_PROVIDER"] = "none"

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_database


@pytest.fixture(scope="session", autouse=True)
def reset_test_db():
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if _tmp_db_file.exists():
        try:
            _tmp_db_file.unlink()
        except OSError:
            pass


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def login_headers(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return login_headers(client, "admin@driveguard-demo.com", "Admin@12345!")


@pytest.fixture()
def responder_headers(client):
    return login_headers(client, "responder@driveguard-demo.com", "Responder@123!")


@pytest.fixture()
def driver_headers(client):
    return login_headers(client, "driver@driveguard-demo.com", "Driver@123!")

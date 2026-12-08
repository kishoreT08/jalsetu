import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.core.database import Base, get_db, SessionLocal
from app.core.rate_limiter import rate_limiter
from app.core.tenant_cache import tenant_cache
from app.main import app
from seed_data import seed

# Reset database, cache, and rate limiter cleanly before each test
@pytest.fixture(autouse=True)
def setup_test_db():
    rate_limiter.requests.clear()
    rate_limiter.tenant_requests.clear()
    rate_limiter.user_ai_requests.clear()
    tenant_cache.clear()
    seed()
    yield

@pytest.fixture
def client():
    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

@pytest.fixture
def resident_token(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "resident_karasangal",
        "password": "password123"
    }, headers={"X-Test-Bypass-Rate-Limit": "true"})
    return res.json()["access_token"]

@pytest.fixture
def officer_token(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "officer_karasangal",
        "password": "password123"
    }, headers={"X-Test-Bypass-Rate-Limit": "true"})
    return res.json()["access_token"]

@pytest.fixture
def worker_token(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "worker_karasangal",
        "password": "password123"
    }, headers={"X-Test-Bypass-Rate-Limit": "true"})
    return res.json()["access_token"]

@pytest.fixture
def admin_token(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "admin_karasangal",
        "password": "password123"
    }, headers={"X-Test-Bypass-Rate-Limit": "true"})
    return res.json()["access_token"]

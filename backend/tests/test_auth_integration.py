"""
Integration Tests for JWT Authentication & Authorization System.
Verifies registration, OAuth2/JSON login flows, profile fetching, and role/token validation.
"""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.db.session import Base, get_db
# Define a clean in-memory SQLite database specifically for auth unit tests with connection sharing
from sqlalchemy.pool import StaticPool
AUTH_TEST_DB_URL = "sqlite:///:memory:"

test_engine = create_engine(
    AUTH_TEST_DB_URL, 
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    """Overrides get_db dependency to point to clean test database."""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_auth_db():
    """Sets up database tables before each test and tears them down after."""
    # Apply override for this test module
    app.dependency_overrides[get_db] = override_get_db
    from backend.app.api.routes.auth import get_current_user
    if get_current_user in app.dependency_overrides:
        del app.dependency_overrides[get_current_user]
    
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    
    # Restore the conftest version to prevent polluting other test files
    from backend.tests.conftest import override_get_db as conftest_override_get_db
    from backend.tests.conftest import mock_get_current_user as conftest_mock_get_current_user
    app.dependency_overrides[get_db] = conftest_override_get_db
    app.dependency_overrides[get_current_user] = conftest_mock_get_current_user


def test_user_registration_success():
    """Tests successful user registration via registration endpoint."""
    response = client.post(
        "/api/auth/register",
        json={"email": "new_user@excelmind.com", "password": "strong_password123"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "new_user@excelmind.com"
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data  # CRITICAL: ensure hashed password is NEVER leaked!


def test_user_registration_duplicate_email():
    """Tests that registering with an already existing email returns a 400 error."""
    # First registration
    client.post(
        "/api/auth/register",
        json={"email": "duplicate@excelmind.com", "password": "password123"}
    )
    
    # Second registration with same email
    response = client.post(
        "/api/auth/register",
        json={"email": "duplicate@excelmind.com", "password": "password456"}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered."


def test_user_login_json_flow():
    """Tests successful JSON-based token login and invalid credentials handling."""
    # 1. Create user
    client.post(
        "/api/auth/register",
        json={"email": "login_json@excelmind.com", "password": "correct_password"}
    )
    
    # 2. Login with correct credentials
    response = client.post(
        "/api/auth/login",
        json={"email": "login_json@excelmind.com", "password": "correct_password"}
    )
    assert response.status_code == 200
    token_data = response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"
    
    # 3. Login with incorrect password
    response_wrong_pwd = client.post(
        "/api/auth/login",
        json={"email": "login_json@excelmind.com", "password": "wrong_password"}
    )
    assert response_wrong_pwd.status_code == 401
    
    # 4. Login with non-existent email
    response_wrong_email = client.post(
        "/api/auth/login",
        json={"email": "missing@excelmind.com", "password": "password123"}
    )
    assert response_wrong_email.status_code == 401


def test_user_login_oauth2_form_flow():
    """Tests OAuth2 standard form-data login (required for Swagger UI compatibility)."""
    # 1. Create user
    client.post(
        "/api/auth/register",
        json={"email": "login_form@excelmind.com", "password": "password123"}
    )
    
    # 2. Login via standard form-encoded data
    response = client.post(
        "/api/auth/token",
        data={"username": "login_form@excelmind.com", "password": "password123"}
    )
    assert response.status_code == 200
    token_data = response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"


def test_protected_profile_endpoint():
    """Tests accessing /api/auth/me with valid, invalid, and missing JWT tokens."""
    email = "profile@excelmind.com"
    password = "password123"
    
    # 1. Create user & login to get token
    client.post(
        "/api/auth/register",
        json={"email": email, "password": password}
    )
    login_response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password}
    )
    token = login_response.json()["access_token"]
    
    # 2. Access profile with valid token in headers
    headers = {"Authorization": f"Bearer {token}"}
    profile_response = client.get("/api/auth/me", headers=headers)
    assert profile_response.status_code == 200
    profile_data = profile_response.json()
    assert profile_data["email"] == email
    assert profile_data["is_active"] is True
    
    # 3. Access profile with invalid token
    invalid_headers = {"Authorization": "Bearer invalid_token_xyz"}
    bad_response = client.get("/api/auth/me", headers=invalid_headers)
    assert bad_response.status_code == 401
    
    # 4. Access profile with no token
    no_token_response = client.get("/api/auth/me")
    assert no_token_response.status_code == 401

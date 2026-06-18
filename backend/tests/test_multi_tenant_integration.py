"""
Multi-tenant Data Isolation & Cross-Access Prevention Integration Tests.
Verifies that User A's data (uploads, analyses, chats, reports) is completely isolated 
and inaccessible to User B, returning proper HTTP 404/403 status codes.
"""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.db.session import Base, get_db
from backend.app.models.orm import User
from backend.app.services.security import create_access_token

# Clean in-memory SQLite database specifically for multi-tenant integration testing
from sqlalchemy.pool import StaticPool
MULTI_TEST_DB_URL = "sqlite:///:memory:"

test_engine = create_engine(
    MULTI_TEST_DB_URL, 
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


# Define clean client using the overridden app
client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_multi_tenant_db():
    """Sets up database tables and users before each test and tears them down after."""
    # Apply dependency override to test app
    app.dependency_overrides[get_db] = override_get_db

    # Temporarily remove mock get_current_user to use real JWT verification
    from backend.app.api.routes.auth import get_current_user
    if get_current_user in app.dependency_overrides:
        del app.dependency_overrides[get_current_user]
        
    Base.metadata.create_all(bind=test_engine)
    
    # Pre-create two distinct users
    db = TestSessionLocal()
    try:
        from backend.app.services.security import hash_password
        user_a = User(
            id="user_a_id",
            email="user_a@example.com",
            hashed_password=hash_password("password_a"),
            is_active=True
        )
        user_b = User(
            id="user_b_id",
            email="user_b@example.com",
            hashed_password=hash_password("password_b"),
            is_active=True
        )
        db.add(user_a)
        db.add(user_b)
        db.commit()
    finally:
        db.close()
        
    yield
    
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    
    # Restore the conftest versions after this module finishes
    from backend.tests.conftest import override_get_db as conftest_override_get_db
    from backend.tests.conftest import mock_get_current_user as conftest_mock_get_current_user
    app.dependency_overrides[get_db] = conftest_override_get_db
    app.dependency_overrides[get_current_user] = conftest_mock_get_current_user


def get_auth_headers(email: str) -> dict:
    """Helper to generate JWT headers for a given user email."""
    access_token = create_access_token(data={"sub": email})
    return {"Authorization": f"Bearer {access_token}"}


def test_upload_isolation():
    """Verifies that uploaded files are visible and downloadable only by the owner."""
    headers_a = get_auth_headers("user_a@example.com")
    headers_b = get_auth_headers("user_b@example.com")
    
    # 1. User A uploads a file
    test_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    assert os.path.exists(test_file_path), f"Test file not found at {test_file_path}"
    
    with open(test_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers_a
        )
    assert response.status_code == 200
    upload_data = response.json()
    upload_id = upload_data["upload_id"]
    
    # 2. User A fetches their upload list -> should contain the uploaded file
    response_list_a = client.get("/api/v1/uploads", headers=headers_a)
    assert response_list_a.status_code == 200
    uploads_a = response_list_a.json()["uploads"]
    assert any(u["upload_id"] == upload_id for u in uploads_a)
    
    # 3. User B fetches their upload list -> should NOT contain the uploaded file of User A
    response_list_b = client.get("/api/v1/uploads", headers=headers_b)
    assert response_list_b.status_code == 200
    uploads_b = response_list_b.json()["uploads"]
    assert not any(u["upload_id"] == upload_id for u in uploads_b)
    
    # 4. User B attempts to access User A's file metadata/download -> should return 404
    response_detail_b = client.get(f"/api/v1/uploads/{upload_id}", headers=headers_b)
    assert response_detail_b.status_code == 404


def test_analysis_isolation():
    """Verifies that a user cannot trigger or view analyses of another user's uploads."""
    headers_a = get_auth_headers("user_a@example.com")
    headers_b = get_auth_headers("user_b@example.com")
    
    # 1. User A uploads a file
    test_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    with open(test_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers_a
        )
    assert response.status_code == 200, f"Upload failed: {response.status_code} - {response.text}"
    upload_id = response.json()["upload_id"]
    
    # 2. User B tries to analyze User A's upload -> should return 404 (Upload not found / access denied)
    response_analyze_b = client.post(
        "/api/v1/analyze",
        json={"upload_id": upload_id, "language": "vi"},
        headers=headers_b
    )
    assert response_analyze_b.status_code == 404
    
    # 3. User A triggers analysis successfully
    response_analyze_a = client.post(
        "/api/v1/analyze",
        json={"upload_id": upload_id, "language": "vi"},
        headers=headers_a
    )
    assert response_analyze_a.status_code == 200
    analysis_id = response_analyze_a.json()["analysis_id"]
    
    # 4. User B tries to fetch analysis results -> should return 404
    response_get_analysis_b = client.get(f"/api/v1/analyze/{analysis_id}", headers=headers_b)
    assert response_get_analysis_b.status_code == 404


def test_chat_isolation():
    """Verifies that a user cannot interact with or view another user's chat sessions."""
    headers_a = get_auth_headers("user_a@example.com")
    headers_b = get_auth_headers("user_b@example.com")
    
    # 1. User A uploads a file
    test_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    with open(test_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers_a
        )
    assert response.status_code == 200, f"Upload failed: {response.status_code} - {response.text}"
    upload_id = response.json()["upload_id"]
    
    # 2. User B tries to start a chat using User A's upload -> should return 404 (Upload not found)
    response_chat_b = client.post(
        "/api/v1/chat",
        json={"upload_id": upload_id, "message": "Tổng doanh thu là bao nhiêu?"},
        headers=headers_b
    )
    assert response_chat_b.status_code == 404
    
    # 3. User A chats successfully
    response_chat_a = client.post(
        "/api/v1/chat",
        json={"upload_id": upload_id, "message": "Tổng doanh thu là bao nhiêu?"},
        headers=headers_a
    )
    assert response_chat_a.status_code == 200
    session_id = response_chat_a.json()["session_id"]
    
    # 4. User B tries to access the history of User A's session -> should return 404
    response_history_b = client.get(f"/api/v1/chat/history/{session_id}", headers=headers_b)
    assert response_history_b.status_code == 404


def test_report_isolation():
    """Verifies that a user cannot preview or download reports for another user's uploads."""
    headers_a = get_auth_headers("user_a@example.com")
    headers_b = get_auth_headers("user_b@example.com")
    
    # 1. User A uploads a file
    test_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    with open(test_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=headers_a
        )
    assert response.status_code == 200, f"Upload failed: {response.status_code} - {response.text}"
    upload_id = response.json()["upload_id"]
    
    # 2. User B tries to fetch report preview -> should return 404 (Upload not found)
    response_preview_b = client.get(f"/api/v1/report/preview/{upload_id}?format=html", headers=headers_b)
    assert response_preview_b.status_code == 404
    
    # 3. User B tries to download pdf report -> should return 404 (Upload not found)
    response_pdf_b = client.get(f"/api/v1/report/download/{upload_id}?format=pdf", headers=headers_b)
    assert response_pdf_b.status_code == 404

import os
import shutil
import pytest
import time
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.mock_db import MockDB
from backend.app.config import settings

client = TestClient(app)


def safe_remove_directory(dir_path, retries=5, delay=0.1):
    """Safely remove a directory with retries to handle Windows file locking"""
    if not os.path.exists(dir_path):
        return
    for i in range(retries):
        try:
            shutil.rmtree(dir_path)
            return
        except PermissionError:
            if i < retries - 1:
                time.sleep(delay)
        except Exception:
            pass


@pytest.fixture(autouse=True)
def setup_and_teardown():
    """Clean up mock database and upload directory before and after tests"""
    # Setup
    db_path = MockDB._db_path
    if os.path.exists(db_path):
        try:
            os.unlink(db_path)
        except Exception:
            pass
    
    safe_remove_directory(settings.UPLOAD_DIR)
        
    yield
    
    # Teardown
    if os.path.exists(db_path):
        try:
            os.unlink(db_path)
        except Exception:
            pass
        
    safe_remove_directory(settings.UPLOAD_DIR)


def test_end_to_end_api_flow():
    sample_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    assert os.path.exists(sample_file_path), f"Sample sales file not found: {sample_file_path}"
    
    # ==========================================
    # 1. Test POST /api/v1/upload
    # ==========================================
    with open(sample_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        )
        
    assert response.status_code == 200
    data = response.json()
    assert "upload_id" in data
    assert data["filename"] == "sample_sales.xlsx"
    assert data["file_size_mb"] > 0
    
    upload_id = data["upload_id"]
    
    # Verify file physically exists on disk (checking both isolated and flat structures)
    expected_saved_path = os.path.join(settings.UPLOAD_DIR, f"{upload_id}.xlsx")
    expected_saved_path_isolated = os.path.join(settings.UPLOAD_DIR, "test_user_id", f"{upload_id}.xlsx")
    assert os.path.exists(expected_saved_path) or os.path.exists(expected_saved_path_isolated)
    
    # Verify database record exists
    from backend.app.db.session import SessionLocal
    db = SessionLocal()
    try:
        from backend.app.models.orm import Upload as ORMUpload
        upload_record = db.query(ORMUpload).filter(ORMUpload.id == upload_id).first()
        assert upload_record is not None
        assert upload_record.id == upload_id
    finally:
        db.close()

    # ==========================================
    # 2. Test GET /api/v1/uploads list
    # ==========================================
    list_response = client.get("/api/v1/uploads")
    assert list_response.status_code == 200
    list_data = list_response.json()
    assert list_data["total"] == 1
    assert list_data["uploads"][0]["upload_id"] == upload_id

    # ==========================================
    # 3. Test POST /api/v1/analyze
    # ==========================================
    analyze_response = client.post(
        "/api/v1/analyze",
        json={"upload_id": upload_id, "analysis_type": "full", "language": "vi"}
    )
    
    assert analyze_response.status_code == 200
    analyze_data = analyze_response.json()
    assert "analysis_id" in analyze_data
    assert analyze_data["upload_id"] == upload_id
    assert analyze_data["status"] == "queued"
    
    analysis_id = analyze_data["analysis_id"]

    # ==========================================
    # 4. Test GET /api/v1/analyze/{analysis_id}
    # ==========================================
    # FastAPI's TestClient runs background tasks synchronously, 
    # so by the time the post returns, the background task has finished executing!
    status_response = client.get(f"/api/v1/analyze/{analysis_id}")
    assert status_response.status_code == 200
    status_data = status_response.json()
    
    assert status_data["analysis_id"] == analysis_id
    assert status_data["status"] == "completed"
    assert status_data["progress"] == 1.0
    
    results = status_data["results"]
    assert results is not None
    assert results["total_sheets"] == 2
    assert "Sales" in results["sheets"]
    assert "Employees" in results["sheets"]
    
    sales_profile = results["sheets"]["Sales"]
    assert sales_profile["sheet_name"] == "Sales"
    assert sales_profile["overview"]["shape"]["rows"] == 100
    assert "Revenue" in sales_profile["numeric_columns"]

    # ==========================================
    # 5. Test DELETE /api/v1/upload/{upload_id}
    # ==========================================
    delete_response = client.delete(f"/api/v1/upload/{upload_id}")
    assert delete_response.status_code == 200
    delete_data = delete_response.json()
    assert delete_data["status"] == "success"
    
    # Verify file physically deleted from disk
    assert not os.path.exists(expected_saved_path)
    assert not os.path.exists(expected_saved_path_isolated)
    
    # Verify database record deleted
    db = SessionLocal()
    try:
        assert db.query(ORMUpload).filter(ORMUpload.id == upload_id).first() is None
        from backend.app.models.orm import Analysis as ORMAnalysis
        assert db.query(ORMAnalysis).filter(ORMAnalysis.upload_id == upload_id).first() is None
    finally:
        db.close()


def test_upload_invalid_format():
    # Try uploading a non-excel file
    response = client.post(
        "/api/v1/upload",
        files={"file": ("test.txt", b"hello world", "text/plain")}
    )
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]


def test_analyze_invalid_upload_id():
    response = client.post(
        "/api/v1/analyze",
        json={"upload_id": "non-existent-uuid"}
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

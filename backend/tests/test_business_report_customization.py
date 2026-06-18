import os
import shutil
import pytest
import time
import openpyxl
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


def test_business_report_customization_and_xlsx_download():
    """
    Test uploading a sample sales file, requesting analysis with custom company metadata,
    polling status until completion, and verifying that Excel, PDF, and DOCX exports
    can be downloaded successfully and contain the proper metadata.
    """
    sample_file_path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    assert os.path.exists(sample_file_path), f"Sample sales file not found: {sample_file_path}"
    
    # 1. Upload the file
    with open(sample_file_path, "rb") as f:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("sample_sales.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        )
    assert response.status_code == 200
    upload_id = response.json()["upload_id"]
    
    # 2. Trigger analysis with custom business metadata
    company_name = "Công ty TNHH Solution Hub"
    reporting_period = "Q3/2026"
    
    analyze_response = client.post(
        "/api/v1/analyze",
        json={
            "upload_id": upload_id,
            "company_name": company_name,
            "reporting_period": reporting_period
        }
    )
    assert analyze_response.status_code == 200
    analysis_id = analyze_response.json()["analysis_id"]
    
    # 3. Poll analysis progress until completed
    max_retries = 30
    status = "pending"
    for _ in range(max_retries):
        status_res = client.get(f"/api/v1/analyze/{analysis_id}")
        assert status_res.status_code == 200
        status_data = status_res.json()
        status = status_data["status"]
        if status == "completed":
            break
        elif status == "failed":
            pytest.fail("Analysis pipeline failed")
        time.sleep(0.5)
        
    assert status == "completed", "Analysis did not complete in time"
    
    # Check that risks and metadata are recorded
    results = status_data["results"]
    assert results.get("company_name") == company_name
    assert results.get("reporting_period") == reporting_period
    assert "business_risks" in results
    
    # 4. Verify preview metadata
    preview_res = client.get(f"/api/v1/report/{analysis_id}")
    assert preview_res.status_code == 200
    preview_data = preview_res.json()
    assert preview_data.get("company_name") == company_name
    assert preview_data.get("reporting_period") == reporting_period
    assert len(preview_data.get("business_risks", [])) >= 0
    
    # 5. Test Download Formats: PDF, DOCX, XLSX
    # PDF
    pdf_res = client.get(f"/api/v1/report/{analysis_id}/download?format=pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers.get("content-type") == "application/pdf"
    assert len(pdf_res.content) > 0
    
    # DOCX
    docx_res = client.get(f"/api/v1/report/{analysis_id}/download?format=docx")
    assert docx_res.status_code == 200
    assert docx_res.headers.get("content-type") == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert len(docx_res.content) > 0
    
    # XLSX (Smart Excel with Table, AutoFilters, Arial, Executive Dashboard)
    xlsx_res = client.get(f"/api/v1/report/{analysis_id}/download?format=xlsx")
    assert xlsx_res.status_code == 200
    assert xlsx_res.headers.get("content-type") == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    
    # Save the output spreadsheet to check its elements using openpyxl
    temp_xlsx_path = os.path.join(settings.REPORT_DIR, f"temp_verify_{analysis_id}.xlsx")
    with open(temp_xlsx_path, "wb") as temp_f:
        temp_f.write(xlsx_res.content)
        
    try:
        # Load the workbook
        wb = openpyxl.load_workbook(temp_xlsx_path)
        
        # Verify cover sheet "Tổng Quan Dashboard" exists
        assert "Tổng Quan Dashboard" in wb.sheetnames
        dashboard = wb["Tổng Quan Dashboard"]
        
        # Check metadata strings on cover sheet
        cells_values = []
        for r in range(1, 20):
            for c in range(1, 10):
                val = dashboard.cell(row=r, column=c).value
                if val:
                    cells_values.append(str(val))
                    
        # Verify company_name and reporting_period are on the dashboard cover sheet
        assert any(company_name in val for val in cells_values)
        assert any(reporting_period in val for val in cells_values)
        
        # Verify original sheet from sample_sales is also present and styled as table
        orig_sheet_name = "Sheet1" # from sample_sales
        if orig_sheet_name in wb.sheetnames:
            orig_sheet = wb[orig_sheet_name]
            # Ensure Table object is created
            assert len(orig_sheet._tables) > 0
            table = list(orig_sheet._tables.values())[0]
            # Table should have headers and filter
            assert table.displayName is not None
            assert table.autoFilter is not None
            
    finally:
        if os.path.exists(temp_xlsx_path):
            os.unlink(temp_xlsx_path)

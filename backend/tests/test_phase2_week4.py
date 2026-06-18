"""
Integration & Unit tests for Phase 2 Week 4: Word (DOCX) & Jinja PDF Report Generation
"""

import os
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.mock_db import MockDB
from backend.app.services.docx_exporter import DocxExporter
from backend.app.services.pdf_generator import PdfGenerator
from backend.app.config import settings

client = TestClient(app)

# Standard mock analysis results compiled in accordance with the DB schema
MOCK_RESULTS = {
    "total_sheets": 2,
    "file_metadata": {
        "filename": "sales_report_2026.xlsx",
        "file_size_mb": 0.12,
        "has_merged_cells": False
    },
    "relationships": [
        {
            "from_sheet": "Employees",
            "from_column": "EmployeeID",
            "to_sheet": "Sales",
            "to_column": "EmployeeID",
            "overlap_percentage": 100.0,
            "relationship_type": "one_to_many"
        }
    ],
    "sheets": {
        "Sales": {
            "name": "Sales",
            "quality_score": 95,
            "overview": {
                "shape": {"rows": 100, "cols": 4},
                "duplicate_rows": 0,
                "memory_usage_kb": 12.5
            },
            "numeric_columns": {
                "Revenue": {
                    "min": 10,
                    "25%": 250,
                    "50%": 500,
                    "75%": 750,
                    "max": 5000
                }
            },
            "anomalies": {
                "outliers": {
                    "Revenue": {
                        "count": 1,
                        "sample_outliers": [5000]
                    }
                },
                "explanations": {
                    "Revenue": "Doanh thu Laptop cao vượt trội đạt đỉnh bất thường vào kỳ nghỉ."
                }
            }
        },
        "Employees": {
            "name": "Employees",
            "quality_score": 100,
            "overview": {
                "shape": {"rows": 10, "cols": 2},
                "duplicate_rows": 0,
                "memory_usage_kb": 1.5
            },
            "numeric_columns": {},
            "anomalies": {
                "outliers": {},
                "explanations": {}
            }
        }
    }
}


def test_docx_exporter_generates_file():
    """Verify that DocxExporter correctly creates a styled .docx report file"""
    analysis_id = "test_docx_week4"
    filepath = DocxExporter.export(analysis_id, MOCK_RESULTS)
    
    assert filepath is not None
    assert os.path.exists(filepath)
    assert os.path.getsize(filepath) > 0
    assert filepath.endswith(".docx")
    
    # Cleanup file
    if os.path.exists(filepath):
        os.remove(filepath)


def test_pdf_generator_generates_file():
    """Verify that PdfGenerator correctly creates a styled .pdf report file"""
    analysis_id = "test_pdf_week4"
    filepath = PdfGenerator.export(analysis_id, MOCK_RESULTS)
    
    assert filepath is not None
    assert os.path.exists(filepath)
    assert os.path.getsize(filepath) > 0
    assert filepath.endswith(".pdf")
    
    # Cleanup file
    if os.path.exists(filepath):
        os.remove(filepath)


def test_get_report_preview_endpoint():
    """Verify GET /api/v1/report/{analysis_id} endpoint returns correct JSON preview payload"""
    analysis_id = "test_api_preview_week4"
    
    # Save a mock analysis record in MockDB
    mock_analysis = {
        "analysis_id": analysis_id,
        "upload_id": "upload_week4",
        "status": "completed",
        "progress": 1.0,
        "created_at": "2026-05-18T10:00:00",
        "completed_at": "2026-05-18T10:01:00",
        "results": MOCK_RESULTS
    }
    MockDB.save_analysis(analysis_id, mock_analysis)
    
    response = client.get(f"/api/v1/report/{analysis_id}")
    assert response.status_code == 200
    
    data = response.json()
    assert data["analysis_id"] == analysis_id
    assert "Báo cáo Kết quả Phân tích Dữ liệu ExcelMind" in data["title"]
    assert len(data["key_findings"]) >= 2
    assert "pdf" in data["available_formats"]
    assert "docx" in data["available_formats"]


def test_download_report_endpoints():
    """Verify GET /api/v1/report/{analysis_id}/download endpoint exports PDF, DOCX and JSON files correctly"""
    analysis_id = "test_api_download_week4"
    
    mock_analysis = {
        "analysis_id": analysis_id,
        "upload_id": "upload_week4",
        "status": "completed",
        "progress": 1.0,
        "created_at": "2026-05-18T10:00:00",
        "completed_at": "2026-05-18T10:01:00",
        "results": MOCK_RESULTS
    }
    MockDB.save_analysis(analysis_id, mock_analysis)
    
    # Test JSON download
    json_response = client.get(f"/api/v1/report/{analysis_id}/download?format=json")
    assert json_response.status_code == 200
    assert json_response.headers["content-type"] == "application/json"
    
    # Test PDF download
    pdf_response = client.get(f"/api/v1/report/{analysis_id}/download?format=pdf")
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    
    # Test DOCX download
    docx_response = client.get(f"/api/v1/report/{analysis_id}/download?format=docx")
    assert docx_response.status_code == 200
    assert docx_response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    
    # Clean up generated files in the report directory
    for fmt in ["pdf", "docx", "json"]:
        path = os.path.join(settings.REPORT_DIR, f"analysis_report_{analysis_id}.{fmt}")
        if os.path.exists(path):
            os.remove(path)

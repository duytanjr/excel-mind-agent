"""
Report Route - Generate and download analysis reports from ORM CSDL.

GET /api/v1/report/{analysis_id}
- Get report metadata and preview (ownership protected)

GET /api/v1/report/{analysis_id}/download?format=pdf
- Download generated report in specified format (ownership protected)
"""

import os
import json
import logging
from typing import Optional, List
from enum import Enum

from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.api.routes.auth import get_current_user
from backend.app.models.orm import User, Upload, Analysis
from backend.app.services.docx_exporter import DocxExporter
from backend.app.services.pdf_generator import PdfGenerator
from backend.app.services.excel_generator import ExcelGenerator
from backend.app.services.excel_parser import ExcelParser
from backend.app.models import ReportFormat, ReportPreviewResponse

logger = logging.getLogger(__name__)
router = APIRouter()


def get_media_type(format: ReportFormat) -> str:
    """Map format to MIME type"""
    media_types = {
        ReportFormat.PDF: "application/pdf",
        ReportFormat.DOCX: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ReportFormat.JSON: "application/json",
        ReportFormat.HTML: "text/html",
        ReportFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    return media_types.get(format, "application/octet-stream")


@router.get("/report/{analysis_id}", response_model=ReportPreviewResponse)
async def get_report_preview(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> ReportPreviewResponse:
    """
    Get report preview and metadata. Ownership isolated.
    """
    # Join Analysis and Upload to filter by current user
    analysis = db.query(Analysis).join(Upload).filter(
        Analysis.id == analysis_id,
        Upload.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Không tìm thấy kết quả phân tích cho ID: {analysis_id} hoặc bạn không có quyền truy cập."
        )
        
    if analysis.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Kết quả phân tích chưa sẵn sàng hoặc đã thất bại. Trạng thái hiện tại: {analysis.status}"
        )

    results = json.loads(analysis.results_json) if analysis.results_json else {}
    sheets_data = results.get("sheets", {})
    total_sheets = results.get("total_sheets", len(sheets_data))
    
    # Calculate key statistics dynamically
    avg_quality_score = 0
    total_outliers = 0
    numeric_cols_count = 0
    
    for sheet_profile in sheets_data.values():
        avg_quality_score += sheet_profile.get("quality_score", 100)
        
        # Count outliers
        anomalies = sheet_profile.get("anomalies", {})
        outliers = anomalies.get("outliers", {})
        for col_meta in outliers.values():
            total_outliers += col_meta.get("count", 0)
            
        numeric_cols_count += len(sheet_profile.get("numeric_columns", {}))

    avg_quality_score = round(avg_quality_score / len(sheets_data)) if sheets_data else 100

    # Compile findings and recommendations
    findings = [
        f"Tệp chứa {total_sheets} bảng tính (Sheets) hoạt động.",
        f"Điểm chất lượng dữ liệu trung bình đạt mức {avg_quality_score}/100.",
        f"Phát hiện tổng cộng {total_outliers} dòng dữ liệu dị biệt (Outliers) thông qua thuật toán Isolation Forest.",
    ]
    
    relationships = results.get("relationships", [])
    if relationships:
        findings.append(f"Phát hiện {len(relationships)} liên kết thực thể (PK/FK) kết nối chéo giữa các sheet.")

    business_risks = results.get("business_risks", [])
    if business_risks:
        findings.append(f"Phát hiện {len(business_risks)} cảnh báo rủi ro nghiệp vụ kinh doanh cần chú ý.")

    recommendations = []
    if business_risks:
        for r in business_risks[:2]:
            recommendations.append(f"Cảnh báo: {r['detail']} -> Đề xuất: {r['recommendation']}")
    
    if total_outliers > 0 and not business_risks:
        recommendations.append("Xem xét làm sạch hoặc chuẩn hóa các giá trị dị biệt được cảnh báo trước khi đào tạo mô hình.")
    if relationships:
        recommendations.append("Sử dụng các cột liên kết được gợi ý để thực hiện gộp bảng (Joins) truy vấn thông tin đa chiều.")
    elif not business_risks:
        recommendations.append("Dữ liệu độc lập tuyến tính, có thể phân tích báo cáo thống kê riêng biệt cho từng sheet.")

    return ReportPreviewResponse(
        analysis_id=analysis_id,
        title="Báo cáo Kết quả Phân tích Dữ liệu ExcelMind",
        executive_summary=(
            f"Bản tổng hợp tóm tắt hồ sơ chất lượng kỹ thuật của tệp Excel nguồn. "
            f"Hệ thống đã thực hiện phân tích thống kê trên {numeric_cols_count} cột số."
        ),
        key_findings=findings,
        charts_count=total_sheets,  # 1 chart per sheet
        recommendations=recommendations,
        available_formats=[ReportFormat.PDF, ReportFormat.DOCX, ReportFormat.JSON, ReportFormat.XLSX],
        company_name=results.get("company_name", "Công ty Cổ phần ExcelMind"),
        reporting_period=results.get("reporting_period", "Quý 1/2026"),
        business_risks=business_risks
    )


@router.get("/report/{analysis_id}/download")
async def download_report(
    analysis_id: str,
    format: ReportFormat = ReportFormat.PDF,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> FileResponse:
    """
    Download generated report in specified format. Ownership isolated.
    """
    # Join Analysis and Upload to check ownership
    analysis = db.query(Analysis).join(Upload).filter(
        Analysis.id == analysis_id,
        Upload.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Không tìm thấy kết quả phân tích cho ID: {analysis_id} hoặc bạn không có quyền truy cập."
        )
        
    if analysis.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Kết quả phân tích chưa sẵn sàng. Trạng thái hiện tại: {analysis.status}"
        )

    results = json.loads(analysis.results_json) if analysis.results_json else {}
    os.makedirs(settings.REPORT_DIR, exist_ok=True)
    
    # Select filename structure
    if format == ReportFormat.PDF:
        report_path = os.path.join(settings.REPORT_DIR, f"analysis_report_{analysis_id}.pdf")
        if not os.path.exists(report_path):
            logger.info(f"Generating PDF report for analysis: {analysis_id}")
            PdfGenerator.export(analysis_id, results)
            
    elif format == ReportFormat.DOCX:
        report_path = os.path.join(settings.REPORT_DIR, f"analysis_report_{analysis_id}.docx")
        if not os.path.exists(report_path):
            logger.info(f"Generating DOCX report for analysis: {analysis_id}")
            DocxExporter.export(analysis_id, results)

    elif format == ReportFormat.XLSX:
        report_path = os.path.join(settings.REPORT_DIR, f"analysis_report_{analysis_id}.xlsx")
        if not os.path.exists(report_path):
            logger.info(f"Generating styled Smart Excel report for analysis: {analysis_id}")
            # Load DataFrames from upload physical file
            upload = analysis.upload
            sheets = ExcelParser.read_all_sheets_as_dataframes(upload.file_path)
            # Retrieve customized metadata
            company_name = results.get("company_name", "Công ty Cổ phần ExcelMind")
            reporting_period = results.get("reporting_period", "Quý 1/2026")
            ExcelGenerator.generate(
                analysis_id=analysis_id,
                results=results,
                sheets=sheets,
                company_name=company_name,
                reporting_period=reporting_period
            )
            
    elif format == ReportFormat.JSON:
        report_path = os.path.join(settings.REPORT_DIR, f"analysis_report_{analysis_id}.json")
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=4)
            
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Định dạng tải báo cáo không được hỗ trợ: {format}"
        )

    # Verify file actually exists before sending
    if not os.path.exists(report_path):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống: Không thể xuất báo cáo định dạng {format}."
        )

    file_metadata = results.get("file_metadata", {})
    original_filename = file_metadata.get("filename", "excel")
    base_name = os.path.splitext(original_filename)[0]

    return FileResponse(
        path=report_path,
        filename=f"Bao_cao_ExcelMind_{base_name}.{format}",
        media_type=get_media_type(format),
    )

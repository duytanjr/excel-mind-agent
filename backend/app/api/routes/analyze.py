"""
Analysis Route - Trigger data analysis on uploaded Excel files using SQL CSDL.

POST /api/v1/analyze
- Accept upload_id from previous upload
- Verify that upload belongs to current_user
- Create Analysis record in DB with queued status
- Parse and profile the Excel data in thread-safe background task
- Save profiling JSON results to database Analysis table

GET /api/v1/analyze/{analysis_id}
- Verify ownership and get analysis status/results
"""

import json
import logging
import pandas as pd
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, status, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.session import get_db, SessionLocal
from backend.app.api.routes.auth import get_current_user
from backend.app.models.orm import User, Upload, Analysis
from backend.app.services.excel_parser import ExcelParser
from backend.app.services.data_profiler import DataProfiler, WorkbookProfiler
from backend.app.services.business_analyst import BusinessAnalystEngine
from backend.app.models import AnalysisRequest, AnalysisResponse, AnalysisStatusResponse

logger = logging.getLogger(__name__)
router = APIRouter()


async def run_analysis_pipeline(
    analysis_id: str,
    upload_id: str,
    language: str,
    company_name: str = "Công ty Cổ phần ExcelMind",
    reporting_period: str = "Quý 1/2026"
) -> None:
    """
    Main analysis pipeline that runs in FastAPI Background Tasks.
    Uses dedicated thread-safe session connection to access database.
    """
    db = SessionLocal()
    try:
        logger.info(f"Starting async analysis pipeline for {analysis_id}...")
        
        # 1. Fetch analysis record
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if not analysis:
            logger.error(f"Analysis record not found for {analysis_id}")
            return
            
        analysis.status = "processing"
        analysis.progress = 0.05
        analysis.step_description = "Khởi tạo tiến trình phân tích dữ liệu..."
        db.commit()
        
        # 2. Fetch upload record
        upload = db.query(Upload).filter(Upload.id == upload_id).first()
        if not upload:
            raise ValueError(f"Upload record not found for upload_id: {upload_id}")
            
        file_path = upload.file_path
        analysis.progress = 0.12
        analysis.step_description = "Đang đọc cấu trúc tệp tin Excel..."
        db.commit()
        
        # 3. Parse workbook and get sheets
        parser = ExcelParser(file_path)
        sheets = ExcelParser.read_all_sheets_as_dataframes(file_path)
        sheet_names = list(sheets.keys())
        
        sheet_profiles = {}
        total_sheets = len(sheet_names)
        
        if total_sheets == 0:
            raise ValueError("Excel file contains no sheets.")
            
        analysis.progress = 0.20
        analysis.step_description = f"Đã nhận diện {total_sheets} sheets. Bắt đầu phân tích từng sheet..."
        db.commit()
            
        # 4. Profile each sheet
        for idx, sheet_name in enumerate(sheet_names):
            # Dynamic progress mapping between 20% and 60%
            current_progress = 0.20 + (idx / total_sheets) * 0.40
            analysis.progress = round(current_progress, 2)
            analysis.step_description = f"Đang phân tích chi tiết dữ liệu sheet '{sheet_name}' ({idx + 1}/{total_sheets})..."
            db.commit()
            
            logger.info(f"[{analysis_id}] Profiling sheet: {sheet_name}")
            df = sheets[sheet_name]
            
            # Run DataProfiler
            profiler = DataProfiler(df, sheet_name=sheet_name, language=language)
            profile_data = profiler.profile()
            
            # Enforce backwards compatibility with the Streamlit frontend's expected keys
            profile_data["shape"] = {"rows": df.shape[0], "columns": df.shape[1]}
            profile_data["columns"] = df.columns.tolist()
            profile_data["duplicate_rows"] = int(df.duplicated().sum()) if df.shape[0] > 0 else 0
            profile_data["quality_score"] = int(profile_data.get("quality_score", 1.0) * 100)
            profile_data["null_percentages"] = (df.isnull().sum() / len(df) * 100).round(2).to_dict() if df.shape[0] > 0 else {}
            
            # Map overview sub-keys for report HTML templates compatibility
            if "overview" not in profile_data:
                profile_data["overview"] = {}
            
            overview = profile_data["overview"]
            overview["shape"] = {"rows": df.shape[0], "cols": df.shape[1], "columns": df.shape[1]}
            overview["duplicate_rows"] = profile_data["duplicate_rows"]
            
            # Safely handle memory usage conversion
            mb = overview.get("memory_usage_mb", 0.0)
            overview["memory_usage_kb"] = round(mb * 1024, 2)
            
            # Convert pandas data types to generic dtype mapping expected by frontend
            dtypes = {}
            for col in df.columns:
                dtype_str = str(df[col].dtype)
                if dtype_str.startswith("int") or dtype_str.startswith("float"):
                    dtypes[col] = "numeric"
                elif dtype_str.startswith("datetime"):
                    dtypes[col] = "datetime"
                else:
                    dtypes[col] = "text"
            profile_data["dtypes"] = dtypes
            
            # Add sample rows (using to_json to safely serialize Timestamp/NaT objects to standard ISO strings)
            profile_data["sample_rows"] = json.loads(df.head(10).to_json(orient="records", date_format="iso"))
            
            # Convert advanced anomalies format to flat list of dicts expected by the frontend
            anomalies_list = []
            outliers = profile_data.get("anomalies", {}).get("outliers", {})
            explanations = profile_data.get("anomalies", {}).get("explanations", {})
            
            for col_name, outlier_info in outliers.items():
                explanation = explanations.get(col_name, "Chưa có giải thích từ AI.")
                # Filter outlier rows
                bounds = outlier_info.get("bounds", {})
                iqr_lower = bounds.get("iqr_lower", 0.0)
                iqr_upper = bounds.get("iqr_upper", 0.0)
                
                # Check which values are outside the IQR bounds
                col_series = df[col_name].dropna()
                outliers_df = df[(df[col_name] < iqr_lower) | (df[col_name] > iqr_upper)]
                
                # Limit to first 5 outliers per column to avoid UI clutter
                for idx_row, row in outliers_df.head(5).iterrows():
                    anomalies_list.append({
                        "column": col_name,
                        "value": float(row[col_name]) if pd.notnull(row[col_name]) else 0.0,
                        "row_index": int(idx_row),
                        "explanation": explanation
                    })
                    
            profile_data["anomalies_list"] = anomalies_list
            sheet_profiles[sheet_name] = profile_data
            
        # 4.1 Detect multi-sheet relationships
        analysis.progress = 0.65
        analysis.step_description = "Đang quét mối quan hệ liên kết dữ liệu giữa các sheets..."
        db.commit()
        
        logger.info(f"[{analysis_id}] Running multi-sheet relationship detection...")
        wb_profiler = WorkbookProfiler(sheets, language=language)
        wb_profile = wb_profiler.profile()
        raw_relationships = wb_profile.get("relationships", [])
        
        # Transform relationships for frontend display
        relationships = []
        for rel in raw_relationships:
            pk = rel.get("pk_candidate")
            fk = rel.get("fk_candidate")
            if pk and fk:
                from_sheet = fk["sheet"]
                from_column = fk["column"]
                to_sheet = pk["sheet"]
                to_column = pk["column"]
                overlap_pct = round(rel.get("coverage_sheet2", 0) * 100, 2)
            else:
                from_sheet = rel["sheet2"]
                from_column = rel["column2"]
                to_sheet = rel["sheet1"]
                to_column = rel["column1"]
                overlap_pct = round(rel.get("coverage_sheet2", 0) * 100, 2)
                
            relationships.append({
                "from_sheet": from_sheet,
                "from_column": from_column,
                "to_sheet": to_sheet,
                "to_column": to_column,
                "overlap_percentage": overlap_pct,
                "relationship_type": rel.get("relationship_type", "unknown")
            })
            
        # 4.2 Run Business Analyst Risk Scan
        analysis.progress = 0.75
        analysis.step_description = "Đang quét các rủi ro nghiệp vụ và tài chính..."
        db.commit()
        
        logger.info(f"[{analysis_id}] Scanning for business risks...")
        all_raw_warnings = []
        for s_name, s_df in sheets.items():
            sheet_warnings = BusinessAnalystEngine.scan_sheet_risks(s_df, s_name)
            all_raw_warnings.extend(sheet_warnings)
            
        # Enrich warnings using BA narrative generator
        analysis.progress = 0.85
        analysis.step_description = "Đang tổng hợp khuyến nghị và viết nhận định BA bằng tiếng Việt..."
        db.commit()
        
        logger.info(f"[{analysis_id}] Generating business insights & narratives...")
        enriched_warnings = BusinessAnalystEngine.generate_ba_narrative(all_raw_warnings)
 
        # 5. Compile final results
        analysis.progress = 0.95
        analysis.step_description = "Đang hoàn tất biên soạn báo cáo..."
        db.commit()
        
        results = {
            "file_name": upload.filename,
            "file_size_kb": round(upload.file_size_mb * 1024, 2),
            "sheets": sheet_profiles,
            "total_sheets": total_sheets,
            "relationships": relationships,
            "business_risks": enriched_warnings,
            "company_name": company_name,
            "reporting_period": reporting_period,
            "created_at": datetime.now().isoformat(),
            "file_metadata": {
                "filename": upload.filename,
                "file_size_mb": upload.file_size_mb,
                "has_merged_cells": parser.has_merged_cells,
            }
        }
        
        # 6. Save completed analysis results
        analysis.status = "completed"
        analysis.progress = 1.0
        analysis.step_description = "Hoàn thành phân tích!"
        analysis.results_json = json.dumps(results, ensure_ascii=False)
        db.commit()
        
        logger.info(f"Async analysis pipeline successfully completed for {analysis_id}")
        
    except Exception as e:
        logger.error(f"Analysis pipeline failed for {analysis_id}: {e}", exc_info=True)
        try:
            analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
            if analysis:
                analysis.status = "failed"
                analysis.progress = 1.0
                analysis.step_description = "Gặp lỗi trong quá trình phân tích."
                analysis.error_message = str(e)
                analysis.results_json = json.dumps({"error": str(e)}, ensure_ascii=False)
                db.commit()
        except Exception as db_ex:
            logger.error(f"Failed to record analysis failure to db: {db_ex}")
    finally:
        db.close()


@router.post("/analyze", response_model=AnalysisResponse)
async def start_analysis(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> AnalysisResponse:
    """
    Start analysis on uploaded Excel file. Only allowed if file belongs to current_user.
    """
    # 1. Validate upload ownership
    upload = db.query(Upload).filter(Upload.id == request.upload_id, Upload.user_id == current_user.id).first()
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Tệp tin upload với ID {request.upload_id} không tồn tại hoặc bạn không có quyền truy cập (Upload not found)."
        )
        
    analysis_id = f"analysis_{request.upload_id[:8]}_{int(datetime.now().timestamp())}"
    
    try:
        # 2. Create Analysis record in database
        db_analysis = Analysis(
            id=analysis_id,
            upload_id=request.upload_id,
            status="queued",
            results_json=None
        )
        db.add(db_analysis)
        db.commit()
        db.refresh(db_analysis)
        
        # 3. Add to FastAPI Background Tasks
        background_tasks.add_task(
            run_analysis_pipeline,
            analysis_id,
            request.upload_id,
            request.language,
            request.company_name,
            request.reporting_period
        )
        
        return AnalysisResponse(
            analysis_id=analysis_id,
            upload_id=request.upload_id,
            status="queued",
            message="Analysis queued. Check status with GET /api/v1/analyze/{analysis_id}",
            created_at=db_analysis.created_at.isoformat(),
        )
        
    except Exception as e:
        logger.error(f"Failed to queue analysis for upload {request.upload_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể khởi tạo tiến trình phân tích: {str(e)}"
        )


@router.get("/analyze/{analysis_id}", response_model=AnalysisStatusResponse)
async def get_analysis_status(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> AnalysisStatusResponse:
    """
    Get analysis status and results. Strict multi-tenant verification.
    """
    # Join Analysis and Upload to filter by current user id
    analysis = db.query(Analysis).join(Upload).filter(
        Analysis.id == analysis_id,
        Upload.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail=f"Kết quả phân tích với ID {analysis_id} không tồn tại hoặc bạn không có quyền truy cập."
        )
        
    # Extract results and error
    results = None
    error_msg = analysis.error_message
    progress = analysis.progress
    step_description = analysis.step_description
    
    if analysis.status == "completed":
        progress = 1.0
        if analysis.results_json:
            results = json.loads(analysis.results_json)
            # Map the anomalies_list to anomalies in the response for the frontend
            if results and "sheets" in results:
                for sheet_name, sheet_data in results["sheets"].items():
                    if "anomalies_list" in sheet_data:
                        sheet_data["anomalies"] = sheet_data["anomalies_list"]
    elif analysis.status == "failed":
        progress = 1.0
        if not error_msg and analysis.results_json:
            try:
                error_data = json.loads(analysis.results_json)
                error_msg = error_data.get("error", "Unknown error occurred.")
            except Exception:
                error_msg = analysis.results_json
                
    # Return response model
    return AnalysisStatusResponse(
        analysis_id=analysis.id,
        upload_id=analysis.upload_id,
        status=analysis.status,
        progress=progress,
        step_description=step_description,
        created_at=analysis.created_at.isoformat(),
        completed_at=analysis.created_at.isoformat() if analysis.status in ("completed", "failed") else None,
        results=results,
        error=error_msg,
    )

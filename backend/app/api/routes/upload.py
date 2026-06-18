"""
Upload Route - Handle Excel file uploads with strict multi-tenant isolation.

POST /api/v1/upload
- Accept Excel file (.xlsx, .xls)
- Validate file size and format
- Store file in user-isolated folder data/uploads/{user_id}/
- Save file metadata and sheet names to ORM Database
- Return upload_id for subsequent operations
"""

import os
import uuid
import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, UploadFile, HTTPException, status, Depends
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.api.routes.auth import get_current_user
from backend.app.models.orm import User, Upload, Analysis
from backend.app.models import UploadResponse
from backend.app.services.excel_parser import ExcelParser

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_excel_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> UploadResponse:
    """
    Upload an Excel file for analysis, strictly isolated by user.
    """
    filename = file.filename or "unknown.xlsx"
    ext = os.path.splitext(filename)[1].lower()
    
    # 1. Validate file format
    if ext not in settings.ALLOWED_EXCEL_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Supported formats: {settings.ALLOWED_EXCEL_FORMATS}"
        )
        
    upload_id = str(uuid.uuid4())
    
    # Isolate storage by user_id
    user_upload_dir = os.path.join(settings.UPLOAD_DIR, current_user.id)
    os.makedirs(user_upload_dir, exist_ok=True)
    file_path = os.path.join(user_upload_dir, f"{upload_id}{ext}")
    
    try:
        # 2. Read contents to measure size
        contents = await file.read()
        size_bytes = len(contents)
        file_size_mb = size_bytes / (1024 * 1024)
        
        # 3. Validate file size
        if file_size_mb > settings.MAX_FILE_SIZE_MB:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File size ({file_size_mb:.2f}MB) exceeds maximum limit of {settings.MAX_FILE_SIZE_MB}MB."
            )
            
        # 4. Save file to isolated directory
        with open(file_path, "wb") as f:
            f.write(contents)
            
        # 5. Load sheet names
        try:
            sheets = ExcelParser.read_all_sheets_as_dataframes(file_path)
            sheet_names_list = list(sheets.keys())
        except Exception as pe:
            logger.warning(f"Failed to parse sheet names during upload: {pe}")
            sheet_names_list = []
            
        sheet_names_json = json.dumps(sheet_names_list)
        
        # 6. Create Upload record in database
        db_upload = Upload(
            id=upload_id,
            filename=filename,
            file_path=file_path,
            file_size_mb=round(file_size_mb, 4),
            sheet_names=sheet_names_json,
            user_id=current_user.id
        )
        db.add(db_upload)
        db.commit()
        db.refresh(db_upload)
        
        logger.info(f"User {current_user.email} uploaded file {filename} (ID: {upload_id}) successfully.")
        
        return UploadResponse(
            upload_id=upload_id,
            filename=filename,
            file_size_mb=round(file_size_mb, 4),
            upload_timestamp=db_upload.created_at.isoformat(),
            message="File uploaded successfully. Use this upload_id for analysis."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Cleanup on failure
        if os.path.exists(file_path):
            try:
                os.unlink(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )


@router.get("/uploads")
async def list_uploads(
    limit: int = 10,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List recent file uploads belonging strictly to the current user (including analysis status).
    """
    query = db.query(Upload).filter(Upload.user_id == current_user.id)
    total = query.count()
    
    uploads = query.order_by(Upload.created_at.desc()).offset(offset).limit(limit).all()
    
    uploads_data = []
    for u in uploads:
        # Get the latest analysis for this upload
        analysis = db.query(Analysis).filter(Analysis.upload_id == u.id).order_by(Analysis.created_at.desc()).first()
        analysis_data = None
        if analysis:
            analysis_data = {
                "analysis_id": analysis.id,
                "status": analysis.status,
                "progress": analysis.progress,
                "step_description": analysis.step_description,
                "completed_at": analysis.created_at.isoformat() if analysis.status in ("completed", "failed") else None
            }
            
        uploads_data.append({
            "upload_id": u.id,
            "filename": u.filename,
            "file_size_mb": u.file_size_mb,
            "upload_timestamp": u.created_at.isoformat(),
            "file_path": u.file_path,
            "status": "uploaded",
            "analysis": analysis_data
        })
        
    return {
        "uploads": uploads_data,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.delete("/upload/{upload_id}")
async def delete_uploaded_file(
    upload_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete an uploaded Excel workbook, its physical file from disk, and all associated analyses/sessions.
    Strictly isolated: users can only delete their own uploads.
    """
    db_upload = db.query(Upload).filter(
        Upload.id == upload_id,
        Upload.user_id == current_user.id
    ).first()
    
    if not db_upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tệp tin không tồn tại hoặc bạn không có quyền xóa tệp này."
        )
        
    file_path = db_upload.file_path
    
    try:
        # Delete the file from physical disk
        if file_path and os.path.exists(file_path):
            try:
                os.unlink(file_path)
                logger.info(f"Deleted physical file: {file_path}")
            except Exception as fe:
                logger.error(f"Failed to delete physical file {file_path}: {fe}")

        # Delete database record (cascades automatically to analyses and chat sessions)
        db.delete(db_upload)
        db.commit()
        
        logger.info(f"User {current_user.email} successfully deleted upload {upload_id}")
        return {"status": "success", "message": "Xóa tệp tin và toàn bộ dữ liệu liên quan thành công."}
        
    except Exception as e:
        db.rollback()
        logger.error(f"Error during upload deletion: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Xóa tệp tin thất bại: {str(e)}"
        )

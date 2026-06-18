from enum import Enum
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr, ConfigDict

# =====================================================================
# 📁 Upload Schemas
# =====================================================================

class UploadResponse(BaseModel):
    """Response model for file upload"""
    upload_id: str
    filename: str
    file_size_mb: float
    upload_timestamp: str
    message: str


# =====================================================================
# 📁 Analysis Schemas
# =====================================================================

class AnalysisRequest(BaseModel):
    """Request model for starting analysis"""
    upload_id: str = Field(..., description="ID từ endpoint upload tệp")
    analysis_type: Optional[str] = Field(
        default="full",
        description="Loại phân tích: full, quick, custom"
    )
    language: str = Field(default="vi", description="Ngôn ngữ kết quả: vi, en")
    company_name: Optional[str] = Field(
        default="Công ty Cổ phần ExcelMind",
        description="Tên công ty hiển thị trên báo cáo"
    )
    reporting_period: Optional[str] = Field(
        default="Quý 1/2026",
        description="Kỳ báo cáo hiển thị"
    )


class AnalysisResponse(BaseModel):
    """Response model for analysis request"""
    analysis_id: str
    upload_id: str
    status: str  # queued, processing, completed, failed
    message: str
    created_at: str


class AnalysisStatusResponse(BaseModel):
    """Response model for analysis status"""
    analysis_id: str
    upload_id: str
    status: str
    progress: float  # 0-1
    step_description: Optional[str] = None  # Mô tả chi tiết tiến độ
    created_at: str
    completed_at: Optional[str] = None
    results: Optional[dict] = None  # Tóm tắt kết quả phân tích
    error: Optional[str] = None


# =====================================================================
# 📁 Report Schemas
# =====================================================================

class ReportFormat(str, Enum):
    """Các định dạng báo cáo được hỗ trợ"""
    PDF = "pdf"
    DOCX = "docx"
    JSON = "json"
    HTML = "html"
    XLSX = "xlsx"


class ReportPreviewResponse(BaseModel):
    """Preview of report (summary)"""
    analysis_id: str
    title: str
    executive_summary: str
    key_findings: List[str]
    charts_count: int
    recommendations: List[str]
    available_formats: List[ReportFormat]
    company_name: Optional[str] = None
    reporting_period: Optional[str] = None
    business_risks: Optional[List[dict]] = None


# =====================================================================
# 📁 Chat Q&A & Sandbox Schemas
# =====================================================================

class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    upload_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    response: str
    charts: List[Dict[str, Any]]
    executed_codes: List[str] = []
    error: Optional[str] = None


class SandboxRequest(BaseModel):
    upload_id: str
    code: str


class SandboxResponse(BaseModel):
    success: bool
    stdout: str
    result: Optional[str] = None
    charts: List[Dict[str, Any]]
    error: Optional[str] = None


# =====================================================================
# 📁 Authentication & User Schemas
# =====================================================================

class UserCreate(BaseModel):
    """Schema for registering a new user."""
    email: EmailStr
    password: str = Field(..., min_length=6, description="Password must be at least 6 characters")


class UserLogin(BaseModel):
    """Schema for logging in."""
    email: EmailStr
    password: str


class UserOut(BaseModel):
    """Schema for returning user data."""
    id: str
    email: EmailStr
    is_active: bool
    is_superuser: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """Schema for returning access tokens."""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Schema for token payload data."""
    email: Optional[str] = None


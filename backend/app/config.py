"""
Configuration settings for ExcelMind Agent Backend

Loads environment variables and provides centralized configuration
using Pydantic settings.
"""

from typing import List, Optional, Any
import os
import platform

# Configure GTK3 path on Windows for WeasyPrint
if platform.system() == "Windows":
    gtk_dirs = [
        r"C:\Program Files\GTK3-Runtime Win64\bin",
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "gtk3", "bin"),
    ]
    for gtk_dir in gtk_dirs:
        if os.path.exists(gtk_dir):
            os.environ["PATH"] = gtk_dir + os.path.pathsep + os.environ["PATH"]
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(gtk_dir)
                except Exception:
                    pass
            break

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict



class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    Use .env file to override defaults.
    See .env.example for all available settings.
    """
    
    # Application Info
    APP_NAME: str = "ExcelMind Agent"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    ENV: str = "development"  # development, staging, production
    
    # LLM Configuration
    LLM_PRIMARY: str = "groq"  # groq, claude, openai
    LLM_MODEL_GROQ: str = "llama-3.3-70b-versatile"
    LLM_MODEL_CLAUDE: str = "claude-3-5-sonnet-20241022"
    LLM_MODEL_OPENAI: str = "gpt-4o"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 4000
    
    # API Keys (KEEP SECURE!)
    GROQ_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    
    # File Upload & Storage
    MAX_FILE_SIZE_MB: int = 100
    UPLOAD_DIR: str = "./data/uploads"
    REPORT_DIR: str = "./data/reports"
    CHART_DIR: str = "./data/charts"
    TEMP_DIR: str = "./data/temp"
    ALLOWED_EXCEL_FORMATS: tuple = (".xlsx", ".xls")
    
    # Session & Cache
    SESSION_TTL_MINUTES: int = 60
    CACHE_TTL_SECONDS: int = 300
    MAX_TOKENS_PER_REQUEST: int = 4000
    MAX_CHAT_HISTORY: int = 10
    
    # Database (PostgreSQL)
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/excelmind_db"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_ECHO: bool = False  # Log SQL queries
    
    # Cache (Redis)
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TIMEOUT: int = 5
    REDIS_ENABLE: bool = True
    
    # Task Queue (Celery)
    CELERY_BROKER: str = "redis://localhost:6379/1"
    CELERY_BACKEND: str = "redis://localhost:6379/2"
    CELERY_MAX_RETRIES: int = 3
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_FILE: str = "./logs/app.log"
    
    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 4
    API_TITLE: str = "ExcelMind Agent API"
    API_VERSION: str = "0.1.0"
    
    # CORS Configuration
    CORS_ORIGINS: Any = ["http://localhost:3000", "http://localhost:8501", "http://localhost:5173", "http://127.0.0.1:5173"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: Any = ["*"]
    CORS_ALLOW_HEADERS: Any = ["*"]
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Frontend (Streamlit)
    STREAMLIT_SERVER_PORT: int = 8501
    STREAMLIT_SERVER_ADDRESS: str = "localhost"
    STREAMLIT_CLIENT_THEME: str = "light"
    
    # Feature Flags
    ENABLE_CHAT: bool = True
    ENABLE_DOCX_EXPORT: bool = True
    ENABLE_ANOMALY_DETECTION: bool = True
    ENABLE_MULTI_FILE_ANALYSIS: bool = False
    
    @field_validator("CORS_ORIGINS", "CORS_ALLOW_METHODS", "CORS_ALLOW_HEADERS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Any) -> Any:
        if isinstance(v, str) and not v.startswith("["):
            return [x.strip() for x in v.split(",")]
        elif isinstance(v, str):
            try:
                import json
                return json.loads(v)
            except Exception:
                pass
        return v
        
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )


# Global settings instance
settings = Settings()

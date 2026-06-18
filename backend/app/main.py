"""
ExcelMind Agent Backend - Main FastAPI Application

This module initializes and configures the FastAPI application with:
- CORS middleware
- Health check endpoints
- API routes
- Error handling
- Logging
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import settings
from backend.app.api.routes import upload, analyze, report, chat, auth

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    
    Startup:
    - Initialize database connections
    - Load models
    - Setup cache connections
    
    Shutdown:
    - Close database connections
    - Cleanup resources
    """
    # Startup
    logger.info("🚀 ExcelMind Agent Backend starting up...")
    from backend.app.db.init_db import init_db
    init_db()
    # TODO: Load cache connections (Redis)
    # TODO: Setup agent orchestrator
    
    yield
    
    # Shutdown
    logger.info("🛑 ExcelMind Agent Backend shutting down...")
    # TODO: Close database connections
    # TODO: Close cache connections
    # TODO: Cleanup temporary files


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Excel Analysis and Report Generation API",
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
)

# TODO: Add other middleware
# - Request logging middleware
# - Error handling middleware
# - Session management middleware


# Health check endpoints
@app.get("/health")
async def health_check():
    """
    Basic health check endpoint.
    
    Returns:
        dict: Status of the application
    """
    # TODO: Check database connection
    # TODO: Check cache connection
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


@app.get("/health/detailed")
async def detailed_health_check():
    """
    Detailed health check including dependencies.
    
    Returns:
        dict: Status of app and all dependencies (DB, Redis, etc.)
    """
    # TODO: Check PostgreSQL connection
    # TODO: Check Redis connection
    # TODO: Check LLM API connectivity
    return {
        "status": "healthy",
        "app": {"status": "ok"},
        "database": {"status": "checking..."},  # TODO
        "cache": {"status": "checking..."},      # TODO
        "llm": {"status": "checking..."},        # TODO
    }


# Include API routes
app.include_router(upload.router, prefix="/api/v1", tags=["Upload"])
app.include_router(analyze.router, prefix="/api/v1", tags=["Analysis"])
app.include_router(report.router, prefix="/api/v1", tags=["Reports"])
app.include_router(chat.router, prefix="/api/v1", tags=["Chat"])

# TODO: Include additional routers
app.include_router(auth.router, prefix="/api", tags=["Authentication"])


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "ExcelMind Agent API",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
    }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    Global exception handler for unhandled errors.
    
    TODO: Implement proper error handling and logging
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return {
        "error": "Internal server error",
        "detail": str(exc) if settings.DEBUG else "An error occurred",
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.API_WORKERS if not settings.DEBUG else 1,
        reload=settings.DEBUG,
    )

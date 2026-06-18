"""
Database Session Management - Handles SQLAlchemy engine and session creation.
Includes a highly robust dual-engine fallback that automatically creates a local SQLite database
if the configured PostgreSQL server is unreachable or offline during startup.
"""

import os
import logging
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError

from backend.app.config import settings

logger = logging.getLogger(__name__)

# Base class for SQLAlchemy ORM models
Base = declarative_base()

# Global database connection engines and sessionmakers
engine = None
SessionLocal = None


def get_sqlite_fallback_url() -> str:
    """Gets or creates the directory for local SQLite database fallback."""
    # Ensure data directory exists
    data_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data"))
    os.makedirs(data_dir, exist_ok=True)
    db_path = os.path.join(data_dir, "excelmind.db")
    return f"sqlite:///{db_path}"


def initialize_database_engine():
    """
    Initializes database engine. Attempts PostgreSQL connection first if configured,
    and falls back to local SQLite if it fails or is offline.
    """
    global engine, SessionLocal
    
    db_url = settings.DATABASE_URL
    is_postgres = db_url.startswith("postgresql")
    
    if is_postgres:
        try:
            logger.info("Connecting to PostgreSQL database...")
            # Try to connect with a short timeout to prevent hang if PG is unreachable
            connect_args = {"connect_timeout": 3} if "postgresql" in db_url else {}
            
            temp_engine = create_engine(
                db_url,
                pool_size=settings.DATABASE_POOL_SIZE,
                max_overflow=settings.DATABASE_MAX_OVERFLOW,
                echo=settings.DATABASE_ECHO,
                connect_args=connect_args
            )
            
            # Verify connectivity immediately
            with temp_engine.connect() as conn:
                pass
                
            engine = temp_engine
            logger.info("Successfully connected to PostgreSQL database!")
        except (OperationalError, Exception) as e:
            logger.warning(
                f"PostgreSQL connection failed ({e}). Falling back to local SQLite database for development."
            )
            engine = None
            
    if engine is None:
        fallback_url = get_sqlite_fallback_url()
        logger.info(f"Initializing local SQLite database: {fallback_url}")
        # SQLite connect arguments
        connect_args = {"check_same_thread": False}
        engine = create_engine(fallback_url, connect_args=connect_args, echo=settings.DATABASE_ECHO)
        
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Initialize globally during module load
initialize_database_engine()


def get_db() -> Generator:
    """
    FastAPI dependency injection provider for DB sessions.
    Automatically closes session after request finishes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

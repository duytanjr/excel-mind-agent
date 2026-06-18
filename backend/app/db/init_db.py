"""
Database Initializer - Creates all database tables defined in ORM models.
Should be called during FastAPI app startup lifespan events.
"""

import logging
from backend.app.db.session import engine, Base
# Import ORM models to register them on Base.metadata before creating tables
from backend.app.models.orm import User, Upload, Analysis, ChatSession

logger = logging.getLogger(__name__)


def init_db() -> bool:
    """
    Initializes database tables.
    Creates all tables if they do not exist, and runs auto-migrations for missing columns.
    """
    try:
        logger.info("Initializing database schemas...")
        Base.metadata.create_all(bind=engine)
        
        # Auto-upgrade database schemas: check if columns exist, if not add them
        from sqlalchemy import inspect, text
        inspector = inspect(engine)
        
        if 'analyses' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('analyses')]
            
            with engine.begin() as conn:
                if 'progress' not in columns:
                    logger.info("Adding column 'progress' to 'analyses' table...")
                    try:
                        conn.execute(text("ALTER TABLE analyses ADD COLUMN progress FLOAT DEFAULT 0.0"))
                    except Exception as col_ex:
                        logger.error(f"Failed to add progress column: {col_ex}")
                        
                if 'step_description' not in columns:
                    logger.info("Adding column 'step_description' to 'analyses' table...")
                    try:
                        conn.execute(text("ALTER TABLE analyses ADD COLUMN step_description VARCHAR(255)"))
                    except Exception as col_ex:
                        logger.error(f"Failed to add step_description column: {col_ex}")
                        
                if 'error_message' not in columns:
                    logger.info("Adding column 'error_message' to 'analyses' table...")
                    try:
                        conn.execute(text("ALTER TABLE analyses ADD COLUMN error_message TEXT"))
                    except Exception as col_ex:
                        logger.error(f"Failed to add error_message column: {col_ex}")
                        
        logger.info("Database schemas initialized successfully!")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize database schemas: {e}", exc_info=True)
        return False

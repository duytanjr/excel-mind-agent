import os
os.environ["EXCELMIND_TESTING"] = "true"

import json
import logging
import pytest
from typing import Optional
from fastapi import Depends, Header
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.db.session import Base, get_db, SessionLocal
from backend.app.api.routes.auth import get_current_user
from backend.app.models.orm import User, Upload, Analysis, ChatSession

logger = logging.getLogger(__name__)

# Single testing in-memory SQLite database with StaticPool for Windows safety and connection sharing
from sqlalchemy.pool import StaticPool

TEST_SHARED_DB_URL = "sqlite:///:memory:"

test_shared_engine = create_engine(
    TEST_SHARED_DB_URL, 
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)

# Configure the globally imported SessionLocal sessionmaker to bind to the test engine
SessionLocal.configure(bind=test_shared_engine)


def override_get_db():
    """
    Overrides get_db dependency. Automatically syncs any MockDB records
    populated by old tests into the SQLite database to maintain 100% compatibility.
    """
    Base.metadata.create_all(bind=test_shared_engine)
    db = SessionLocal()
    try:
        from backend.app.services.mock_db import MockDB
        db_data = MockDB._load_db()
        
        # Track already added IDs to prevent UNIQUE constraint violations
        added_uploads = set(u.id for u in db.query(Upload).all())
        added_analyses = set(a.id for a in db.query(Analysis).all())
        added_sessions = set(s.session_id for s in db.query(ChatSession).all())
        
        # Helper to ensure parent Upload exists
        def ensure_upload_exists(up_id: str):
            if up_id not in added_uploads:
                db_up = Upload(
                    id=up_id,
                    filename="unknown.xlsx",
                    file_path="unknown_path",
                    file_size_mb=0.1,
                    sheet_names="[]",
                    user_id="test_user_id"
                )
                db.add(db_up)
                added_uploads.add(up_id)
        
        # 1. Sync Uploads
        for upload_id, metadata in db_data.get("uploads", {}).items():
            if upload_id not in added_uploads:
                db_upload = Upload(
                    id=upload_id,
                    filename=metadata.get("filename", "unknown.xlsx"),
                    file_path=metadata.get("file_path", "unknown_path"),
                    file_size_mb=metadata.get("file_size_mb", 0.1),
                    sheet_names=json.dumps(metadata.get("sheet_names", [])),
                    user_id="test_user_id"
                )
                db.add(db_upload)
                added_uploads.add(upload_id)
                
        # 2. Sync Analyses
        for analysis_id, data in db_data.get("analyses", {}).items():
            if analysis_id not in added_analyses:
                upload_id = data.get("upload_id")
                ensure_upload_exists(upload_id)
                
                db_analysis = Analysis(
                    id=analysis_id,
                    upload_id=upload_id,
                    status=data.get("status", "completed"),
                    results_json=json.dumps(data.get("results", data.get("results_json", {})))
                )
                db.add(db_analysis)
                added_analyses.add(analysis_id)
                
        # 3. Sync ChatSessions
        for session_id, data in db_data.get("chat_sessions", {}).items():
            if session_id not in added_sessions:
                upload_id = data.get("upload_id", "dummy_upload")
                ensure_upload_exists(upload_id)
                    
                db_sess = ChatSession(
                    session_id=session_id,
                    upload_id=upload_id,
                    history_json=json.dumps(data.get("chat_history", [])),
                    running_memory=data.get("running_memory")
                )
                db.add(db_sess)
                added_sessions.add(session_id)
                
        db.commit()
    except Exception as e:
        logger.warning(f"Failed to sync MockDB to testing database: {e}")
        
    try:
        yield db
    finally:
        # Sync back from CSDL to MockDB so that old test assertions pass perfectly!
        try:
            from backend.app.services.mock_db import MockDB
            
            # 1. Sync Uploads
            for u in db.query(Upload).all():
                MockDB.save_upload(u.id, {
                    "upload_id": u.id,
                    "filename": u.filename,
                    "file_path": u.file_path,
                    "file_size_mb": u.file_size_mb,
                    "upload_timestamp": u.created_at.isoformat(),
                    "sheet_names": json.loads(u.sheet_names) if u.sheet_names else [],
                    "status": "uploaded"
                })
                
            # 2. Sync Analyses
            for a in db.query(Analysis).all():
                MockDB.save_analysis(a.id, {
                    "analysis_id": a.id,
                    "upload_id": a.upload_id,
                    "status": a.status,
                    "progress": 1.0 if a.status in ("completed", "failed") else 0.5,
                    "created_at": a.created_at.isoformat(),
                    "completed_at": a.created_at.isoformat() if a.status in ("completed", "failed") else None,
                    "results": json.loads(a.results_json) if a.results_json else None
                })
                
            # 3. Sync ChatSessions
            for s in db.query(ChatSession).all():
                MockDB.save_chat_session(s.session_id, {
                    "session_id": s.session_id,
                    "upload_id": s.upload_id,
                    "chat_history": json.loads(s.history_json) if s.history_json else [],
                    "running_memory": s.running_memory,
                    "created_at": s.created_at.isoformat()
                })
        except Exception as sync_back_ex:
            logger.warning(f"Failed to sync back SQLite to MockDB: {sync_back_ex}")
            
        db.close()


async def mock_get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(override_get_db)
):
    """
    Overrides get_current_user dependency. Decodes actual JWT tokens if present
    (supporting test_auth_integration.py), otherwise defaults to a default mock user.
    """
    if authorization and authorization.startswith("Bearer "):
        import jwt
        from backend.app.config import settings
        try:
            token = authorization.split(" ")[1]
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            email = payload.get("sub")
            if email:
                user = db.query(User).filter(User.email == email).first()
                if user:
                    return user
        except Exception:
            pass
            
    # Fallback to test user for backward compatibility
    user = db.query(User).filter(User.email == "test@example.com").first()
    if not user:
        user = User(
            id="test_user_id",
            email="test@example.com",
            hashed_password="mock_hashed_password",
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


# Apply global overrides to FastAPI app during testing
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = mock_get_current_user


@pytest.fixture(scope="session", autouse=True)
def setup_shared_database():
    """Sets up the database schema before the entire test run and cleans it up after."""
    Base.metadata.create_all(bind=test_shared_engine)
    
    # Pre-create test user
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "test@example.com").first()
        if not user:
            user = User(
                id="test_user_id",
                email="test@example.com",
                hashed_password="mock_hashed_password",
                is_active=True
            )
            db.add(user)
            db.commit()
    finally:
        db.close()
        
    yield
    
    Base.metadata.drop_all(bind=test_shared_engine)
    test_shared_engine.dispose()

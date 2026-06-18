"""
Integration Tests for Database Infrastructure & ORM Models.
Verifies engine creation, table initialization, and full CRUD operations on all tables.
"""

import os
import json
import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.session import Base
from backend.app.db.init_db import init_db
from backend.app.models.orm import User, Upload, Analysis, ChatSession

# Define a clean in-memory SQLite database specifically for unit tests
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(name="db_session")
def fixture_db_session():
    """Provides a clean transactional database session for each test case."""
    test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    
    # Create all tables in memory
    Base.metadata.create_all(bind=test_engine)
    
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


def test_database_schema_initialization():
    """Tests that init_db function returns True and schemas are generated cleanly."""
    # This also covers the main init_db flow
    assert init_db() is True


def test_user_crud_operations(db_session):
    """Tests full CRUD operations on User model."""
    # 1. Create User
    new_user = User(
        email="test_user@excelmind.com",
        hashed_password="secure_password_hash",
        is_active=True,
        is_superuser=False
    )
    db_session.add(new_user)
    db_session.commit()
    db_session.refresh(new_user)
    
    assert new_user.id is not None
    assert new_user.email == "test_user@excelmind.com"
    assert new_user.is_active is True
    assert isinstance(new_user.created_at, datetime)

    # 2. Read User
    user_id = new_user.id
    db_user = db_session.query(User).filter(User.id == user_id).first()
    assert db_user is not None
    assert db_user.email == "test_user@excelmind.com"

    # 3. Update User
    db_user.is_superuser = True
    db_session.commit()
    db_session.refresh(db_user)
    assert db_user.is_superuser is True

    # 4. Delete User
    db_session.delete(db_user)
    db_session.commit()
    
    deleted_user = db_session.query(User).filter(User.id == user_id).first()
    assert deleted_user is None


def test_upload_and_relationships(db_session):
    """Tests Upload ORM model and relationship linking with User."""
    # Create user
    user = User(
        email="owner@excelmind.com",
        hashed_password="password_hash"
    )
    db_session.add(user)
    db_session.commit()
    
    # Create upload linked to user
    sheet_list = ["Sales", "Inventory", "KPI"]
    new_upload = Upload(
        filename="sales_2026.xlsx",
        file_path="/data/uploads/sales_2026.xlsx",
        file_size_mb=4.5,
        sheet_names=json.dumps(sheet_list),
        user_id=user.id
    )
    db_session.add(new_upload)
    db_session.commit()
    db_session.refresh(new_upload)
    
    assert new_upload.id is not None
    assert new_upload.user_id == user.id
    assert json.loads(new_upload.sheet_names) == sheet_list

    # Verify relationship from User side
    db_session.refresh(user)
    assert len(user.uploads) == 1
    assert user.uploads[0].filename == "sales_2026.xlsx"
    
    # Verify relationship from Upload side
    assert new_upload.user.email == "owner@excelmind.com"


def test_analysis_creation_and_cascade(db_session):
    """Tests Analysis ORM model, relationship and CASCADE delete behavior."""
    # Create upload
    upload = Upload(
        filename="temp.xlsx",
        file_path="/data/temp.xlsx",
        file_size_mb=1.2,
        sheet_names=json.dumps(["Sheet1"])
    )
    db_session.add(upload)
    db_session.commit()
    
    # Create analysis
    analysis_results = {
        "overview": {"rows": 100, "cols": 5},
        "quality_score": 0.95
    }
    analysis = Analysis(
        upload_id=upload.id,
        status="completed",
        results_json=json.dumps(analysis_results)
    )
    db_session.add(analysis)
    db_session.commit()
    db_session.refresh(analysis)
    
    assert analysis.id is not None
    assert analysis.status == "completed"
    assert json.loads(analysis.results_json)["quality_score"] == 0.95
    assert analysis.upload.filename == "temp.xlsx"

    # Verify relationship
    db_session.refresh(upload)
    assert len(upload.analyses) == 1
    assert upload.analyses[0].status == "completed"

    # Test CASCADE delete (deleting Upload should delete linked Analysis)
    analysis_id = analysis.id
    db_session.delete(upload)
    db_session.commit()
    
    db_analysis = db_session.query(Analysis).filter(Analysis.id == analysis_id).first()
    assert db_analysis is None


def test_chat_session_state(db_session):
    """Tests ChatSession storage of history and running memory."""
    # Create upload
    upload = Upload(
        filename="chat.xlsx",
        file_path="/data/chat.xlsx",
        file_size_mb=0.8,
        sheet_names=json.dumps(["Data"])
    )
    db_session.add(upload)
    db_session.commit()
    
    # Create chat session
    chat_history = [
        {"role": "user", "content": "Hello BA AI"},
        {"role": "assistant", "content": "Chào bạn, tôi là BA AI!"}
    ]
    chat = ChatSession(
        session_id="session-uuid-12345",
        upload_id=upload.id,
        history_json=json.dumps(chat_history),
        running_memory="Người dùng chào hỏi bằng tiếng Việt."
    )
    db_session.add(chat)
    db_session.commit()
    db_session.refresh(chat)
    
    assert chat.id is not None
    assert chat.session_id == "session-uuid-12345"
    assert chat.running_memory == "Người dùng chào hỏi bằng tiếng Việt."
    assert json.loads(chat.history_json) == chat_history
    assert chat.upload.filename == "chat.xlsx"

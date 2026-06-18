import os
import json
import threading
from typing import Dict, Any, Optional

class MockDB:
    """
    Lightweight, thread-safe JSON-based Mock DB for Phase 1 MVP.
    Stores data in data/db_mock.json.
    """
    _lock = threading.Lock()
    _db_path = "data/db_mock.json"

    @classmethod
    def _load_db(cls) -> Dict[str, Any]:
        os.makedirs(os.path.dirname(cls._db_path), exist_ok=True)
        if not os.path.exists(cls._db_path):
            default_data = {"uploads": {}, "analyses": {}, "chat_sessions": {}}
            cls._save_db(default_data)
            return default_data
        try:
            with open(cls._db_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"uploads": {}, "analyses": {}, "chat_sessions": {}}

    @classmethod
    def _save_db(cls, db_data: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(cls._db_path), exist_ok=True)
        with open(cls._db_path, "w", encoding="utf-8") as f:
            json.dump(db_data, f, ensure_ascii=False, indent=2)

    @classmethod
    def get_upload(cls, upload_id: str) -> Optional[Dict[str, Any]]:
        with cls._lock:
            db = cls._load_db()
            return db.get("uploads", {}).get(upload_id)

    @classmethod
    def save_upload(cls, upload_id: str, metadata: Dict[str, Any]) -> None:
        with cls._lock:
            db = cls._load_db()
            if "uploads" not in db:
                db["uploads"] = {}
            db["uploads"][upload_id] = metadata
            cls._save_db(db)

    @classmethod
    def get_analysis(cls, analysis_id: str) -> Optional[Dict[str, Any]]:
        with cls._lock:
            db = cls._load_db()
            return db.get("analyses", {}).get(analysis_id)

    @classmethod
    def save_analysis(cls, analysis_id: str, data: Dict[str, Any]) -> None:
        with cls._lock:
            db = cls._load_db()
            if "analyses" not in db:
                db["analyses"] = {}
            db["analyses"][analysis_id] = data
            cls._save_db(db)

    @classmethod
    def get_chat_session(cls, session_id: str) -> Optional[Dict[str, Any]]:
        with cls._lock:
            db = cls._load_db()
            return db.get("chat_sessions", {}).get(session_id)

    @classmethod
    def save_chat_session(cls, session_id: str, data: Dict[str, Any]) -> None:
        with cls._lock:
            db = cls._load_db()
            if "chat_sessions" not in db:
                db["chat_sessions"] = {}
            db["chat_sessions"][session_id] = data
            cls._save_db(db)

import pytest
import os
import uuid
import pandas as pd
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.mock_db import MockDB
from backend.app.services.excel_parser import ExcelParser

client = TestClient(app)


def test_mock_db_chat_session_storage():
    session_id = f"test_session_{uuid.uuid4()}"
    upload_id = f"test_upload_{uuid.uuid4()}"
    
    # Save a chat session
    session_data = {
        "session_id": session_id,
        "upload_id": upload_id,
        "chat_history": [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there! I am your BA."}
        ],
        "created_at": "2026-05-18T12:00:00"
    }
    
    MockDB.save_chat_session(session_id, session_data)
    
    # Retrieve and assert
    retrieved = MockDB.get_chat_session(session_id)
    assert retrieved is not None
    assert retrieved["session_id"] == session_id
    assert retrieved["upload_id"] == upload_id
    assert len(retrieved["chat_history"]) == 2
    assert retrieved["chat_history"][0]["role"] == "user"


def test_excel_parser_read_all_sheets_utility():
    sample_path = "backend/tests/data/sample_sales.xlsx"
    assert os.path.exists(sample_path), "Sample Excel file must exist to run tests."
    
    sheets = ExcelParser.read_all_sheets_as_dataframes(sample_path)
    assert isinstance(sheets, dict)
    assert len(sheets) > 0
    assert "Sales" in sheets
    assert isinstance(sheets["Sales"], pd.DataFrame)


@pytest.mark.asyncio
async def test_fastapi_chat_route_endpoint_success():
    # 1. Setup mock upload file metadata in MockDB
    upload_id = f"test_upload_id_{uuid.uuid4()}"
    sample_path = "backend/tests/data/sample_sales.xlsx"
    
    upload_metadata = {
        "upload_id": upload_id,
        "filename": "sample_sales.xlsx",
        "file_path": sample_path,
        "size_bytes": 12345,
        "created_at": "2026-05-18T12:00:00"
    }
    MockDB.save_upload(upload_id, upload_metadata)

    # 2. Setup mock LLM responses inside ChatAgent process call
    mock_llm_response = MagicMock()
    mock_llm_response.content = """
Thought: Tôi cần tính doanh thu của Laptop.
Action: execute_code
Action Input:
```python
sheets['Sales']['Revenue'].sum()
```
"""
    mock_llm_final = MagicMock()
    mock_llm_final.content = """
Thought: Tôi có doanh thu Laptop rồi. Tôi sẽ đưa ra Final Answer.
Final Answer: Doanh thu Laptop thu được của bạn là **2,530.0 USD**. Đây là tín hiệu tốt.
"""

    # We patch the langchain invoke call inside the ReAct loop
    mock_agent_llm = MagicMock()
    mock_agent_llm.ainvoke = AsyncMock()
    mock_agent_llm.ainvoke.side_effect = [mock_llm_response, mock_llm_final]

    with patch("backend.app.agents.chat_agent.ChatAgent._init_llm") as mock_init:
        mock_init.return_value = mock_agent_llm

        # 3. Call Chat API using TestClient
        payload = {
            "upload_id": upload_id,
            "message": "Tính tổng doanh thu Laptop"
        }
        
        response = client.post("/api/v1/chat", json=payload)
        
        # 4. Verify API response
        assert response.status_code == 200
        data = response.json()
        
        assert "session_id" in data
        assert "response" in data
        assert "2,530.0 USD" in data["response"]
        assert isinstance(data["charts"], list)
        
        # 5. Check session was created in MockDB
        session_id = data["session_id"]
        saved_session = MockDB.get_chat_session(session_id)
        assert saved_session is not None
        assert len(saved_session["chat_history"]) == 2
        assert saved_session["chat_history"][0]["content"] == "Tính tổng doanh thu Laptop"
        assert "2,530.0 USD" in saved_session["chat_history"][1]["content"]


def test_fastapi_chat_route_invalid_upload_id():
    payload = {
        "upload_id": "non_existent_id",
        "message": "Hello"
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 404
    assert "không tồn tại" in response.json()["detail"]

"""
Integration & Unit tests for Phase 2 Week 5: Memory Summarization & Sandbox Execution
"""

import os
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import pandas as pd

from backend.app.main import app
from backend.app.services.mock_db import MockDB
from backend.app.services.excel_parser import ExcelParser
from backend.app.agents.chat_agent import ChatAgent
from backend.app.api.routes.chat import SandboxRequest, SandboxResponse

client = TestClient(app)
SAMPLE_SALES_PATH = os.path.join("backend", "tests", "data", "sample_sales.xlsx")


def test_compressed_schema_generation():
    """Verify that generate_compressed_schema produces a condensed representation without raw rows"""
    assert os.path.exists(SAMPLE_SALES_PATH), f"Test data not found: {SAMPLE_SALES_PATH}"
    sheets = ExcelParser.read_all_sheets_as_dataframes(SAMPLE_SALES_PATH)
    
    agent = ChatAgent()
    compressed_schema = agent.generate_compressed_schema(sheets)
    
    assert compressed_schema is not None
    assert "Sales" in compressed_schema
    assert "Employees" in compressed_schema
    assert "dòng" in compressed_schema
    assert "cột" in compressed_schema
    
    # Verify that it is indeed compressed (no row previews present!)
    assert "Row 0 Preview:" not in compressed_schema
    assert "Revenue" in compressed_schema


@pytest.mark.asyncio
async def test_running_memory_summarization_mocked():
    """Verify that summarize_conversation_history triggers LLM summarization correctly"""
    agent = ChatAgent()
    
    # Mock LLM invoke method
    mock_response = AsyncMock()
    mock_response.content = "Tóm tắt: Đang tìm kiếm sản phẩm Laptop có doanh thu đột biến cao."
    agent.llm = AsyncMock()
    agent.llm.ainvoke = AsyncMock(return_value=mock_response)
    
    history = [
        {"role": "user", "content": "Chào bạn, hãy giúp tôi phân tích doanh thu sản phẩm."},
        {"role": "assistant", "content": "Tôi có thể giúp bạn! Sheet Sales chứa doanh thu của bạn."},
        {"role": "user", "content": "Laptop bán chạy nhất đúng không?"},
        {"role": "assistant", "content": "Đúng vậy, Laptop đạt doanh thu cao nhất."},
    ]
    
    summary = await agent.summarize_conversation_history(history)
    assert summary == "Tóm tắt: Đang tìm kiếm sản phẩm Laptop có doanh thu đột biến cao."
    agent.llm.ainvoke.assert_called_once()


@pytest.mark.asyncio
@patch("backend.app.agents.chat_agent.ChatAgent.summarize_conversation_history")
@patch("backend.app.agents.chat_agent.ChatAgent.process")
async def test_chat_history_pruning_and_summarization_trigger(mock_process, mock_summarize):
    """Verify that chat endpoint prunes chat history and sets running_memory when history exceeds 6 messages"""
    mock_summarize.return_value = "Tóm tắt đàm thoại mẫu"
    mock_process.return_value = ("Câu trả lời cuối cùng mẫu.", [], ["df = sheets['Sales']"])
    
    session_id = "test_session_pruning_week5"
    upload_id = "test_upload_pruning_week5"
    
    # Pre-populate MockDB with upload metadata
    MockDB.save_upload(upload_id, {
        "upload_id": upload_id,
        "file_path": SAMPLE_SALES_PATH,
        "filename": "sample_sales.xlsx"
    })
    
    # Populate a long history (6 messages already exist)
    chat_history = [
        {"role": "user", "content": "Tin nhắn 1"},
        {"role": "assistant", "content": "Phản hồi 1"},
        {"role": "user", "content": "Tin nhắn 2"},
        {"role": "assistant", "content": "Phản hồi 2"},
        {"role": "user", "content": "Tin nhắn 3"},
        {"role": "assistant", "content": "Phản hồi 3"}
    ]
    
    MockDB.save_chat_session(session_id, {
        "session_id": session_id,
        "upload_id": upload_id,
        "chat_history": chat_history,
        "running_memory": None
    })
    
    # Sending the 7th message, triggering length > 6 post-append
    response = client.post("/api/v1/chat", json={
        "session_id": session_id,
        "upload_id": upload_id,
        "message": "Tin nhắn thứ 4 của người dùng"
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["response"] == "Câu trả lời cuối cùng mẫu."
    
    # Retrieve updated session from MockDB
    session = MockDB.get_chat_session(session_id)
    assert session["running_memory"] == "Tóm tắt đàm thoại mẫu"
    
    # Pruned history should contain only the last 4 messages (2 rounds of Q&A)
    # The 7th query and 7th response, plus the preceding Q&A round.
    assert len(session["chat_history"]) == 4
    assert session["chat_history"][-2]["content"] == "Tin nhắn thứ 4 của người dùng"
    assert session["chat_history"][-1]["content"] == "Câu trả lời cuối cùng mẫu."


def test_sandbox_run_api_endpoint_success():
    """Verify that POST /chat/sandbox/run executes secure Pandas code and returns results"""
    upload_id = "test_upload_sandbox_success"
    MockDB.save_upload(upload_id, {
        "upload_id": upload_id,
        "file_path": SAMPLE_SALES_PATH,
        "filename": "sample_sales.xlsx"
    })
    
    # Valid code querying sheet sum
    code = (
        "df = sheets['Sales']\n"
        "result = df['Revenue'].sum()\n"
        "print('Summing revenue completed!')\n"
        "result"
    )
    
    response = client.post("/api/v1/chat/sandbox/run", json={
        "upload_id": upload_id,
        "code": code
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "Summing revenue completed!" in data["stdout"]
    
    # The sum of Revenue column should be calculated and returned
    sheets = ExcelParser.read_all_sheets_as_dataframes(SAMPLE_SALES_PATH)
    expected_sum = sheets["Sales"]["Revenue"].sum()
    assert str(int(float(data["result"]))) == str(int(expected_sum))
    assert len(data["charts"]) == 0
    assert data["error"] is None


def test_sandbox_run_api_endpoint_insecure_code():
    """Verify that POST /chat/sandbox/run rejects code violating security policies"""
    upload_id = "test_upload_sandbox_insecure"
    MockDB.save_upload(upload_id, {
        "upload_id": upload_id,
        "file_path": SAMPLE_SALES_PATH,
        "filename": "sample_sales.xlsx"
    })
    
    # Insecure code violating AST safety policy (contains import statement)
    code = "import os\nos.getcwd()"
    
    response = client.post("/api/v1/chat/sandbox/run", json={
        "upload_id": upload_id,
        "code": code
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is False
    assert data["result"] is None
    assert "bị cấm" in data["error"] or "bảo mật" in data["error"]


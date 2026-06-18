import logging
import uuid
import os
import json
from typing import Dict, Any, List, Optional
import pandas as pd
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.api.routes.auth import get_current_user
from backend.app.models.orm import User, Upload, ChatSession
from backend.app.services.excel_parser import ExcelParser
from backend.app.agents.chat_agent import ChatAgent
from backend.app.models import ChatRequest, ChatResponse, SandboxRequest, SandboxResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat_with_excel(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    POST /chat endpoint to converse with Excel sheet using safe sandbox.
    Fully authenticated and isolated for each user using SQL DB.
    """
    logger.info(f"Received chat request for upload_id={request.upload_id}, session_id={request.session_id}")

    # 1. Validate session_id and ownership
    session_id = request.session_id
    if not session_id:
        session_id = str(uuid.uuid4())
        logger.info(f"Generated new session_id: {session_id}")

    db_session = db.query(ChatSession).filter(ChatSession.session_id == session_id).first()
    
    if db_session:
        # Verify ownership of the referenced upload
        upload = db.query(Upload).filter(
            Upload.id == db_session.upload_id,
            Upload.user_id == current_user.id
        ).first()
        if not upload:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy phiên làm việc tương ứng hoặc bạn không có quyền truy cập."
            )
    else:
        # Create a new session, verify upload_id belongs to user
        upload = db.query(Upload).filter(
            Upload.id == request.upload_id,
            Upload.user_id == current_user.id
        ).first()
        if not upload:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Upload ID '{request.upload_id}' không tồn tại hoặc bạn không có quyền truy cập."
            )
            
        db_session = ChatSession(
            session_id=session_id,
            upload_id=request.upload_id,
            history_json=json.dumps([]),
            running_memory=None
        )
        db.add(db_session)
        db.commit()
        db.refresh(db_session)

    file_path = upload.file_path
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tệp Excel tương ứng không tìm thấy trên máy chủ."
        )

    # 2. Get chat history and running memory from CSDL
    chat_history = json.loads(db_session.history_json) if db_session.history_json else []
    running_memory = db_session.running_memory

    # 3. Load Excel file into DataFrames (Unmerge and fill automatically!)
    try:
        sheets = ExcelParser.read_all_sheets_as_dataframes(file_path)
    except Exception as e:
        logger.error(f"Failed to parse Excel workbook: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi nạp workbook Excel: {str(e)}"
        )

    # 4. Run the ChatAgent ReAct loop
    try:
        agent = ChatAgent()
        response_text, figures, executed_codes = await agent.process(
            question=request.message,
            sheets=sheets,
            chat_history=chat_history,
            running_memory=running_memory
        )
    except Exception as e:
        logger.error(f"Error during agent reasoning: {e}")
        return ChatResponse(
            session_id=session_id,
            response="Đã xảy ra lỗi hệ thống trong khi AI đang suy nghĩ.",
            charts=[],
            executed_codes=[],
            error=str(e)
        )

    # 5. Convert plotly figures to JSON-compatible dictionaries (safely handle numpy types)
    chart_dicts = []
    for fig in figures:
        try:
            chart_dicts.append(json.loads(fig.to_json()))
        except Exception as ce:
            logger.error(f"Failed to serialize plotly figure to dict: {ce}")

    # 6. Update chat session history
    chat_history.append({"role": "user", "content": request.message})
    chat_history.append({"role": "assistant", "content": response_text})
    
    # Prune chat history and compress old context if it gets too long (> 6 messages)
    if len(chat_history) > 6:
        try:
            logger.info("Triggering automatic context summarization for long-term chat memory.")
            running_memory = await agent.summarize_conversation_history(chat_history)
            db_session.running_memory = running_memory
            # Keep only the last 4 messages (2 rounds of Q&A) for prompt token optimization
            chat_history = chat_history[-4:]
        except Exception as se:
            logger.error(f"Failed to compress chat context: {se}")
    
    db_session.history_json = json.dumps(chat_history, ensure_ascii=False)
    db.commit()

    return ChatResponse(
        session_id=session_id,
        response=response_text,
        charts=chart_dicts,
        executed_codes=executed_codes,
        error=None
    )


from backend.app.tools.sandbox import PandasSandbox

@router.post("/chat/sandbox/run", response_model=SandboxResponse)
async def run_sandbox_code(
    request: SandboxRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    POST /chat/sandbox/run endpoint to execute AST-secured Pandas commands
    directly from the frontend Code Playground. Strictly multi-tenant isolated.
    """
    logger.info(f"Received sandbox run request for upload_id={request.upload_id}")
    
    # 1. Validate upload ownership
    upload = db.query(Upload).filter(
        Upload.id == request.upload_id,
        Upload.user_id == current_user.id
    ).first()
    
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Upload ID '{request.upload_id}' không tồn tại hoặc bạn không có quyền truy cập."
        )

    file_path = upload.file_path
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tệp Excel tương ứng không tìm thấy trên máy chủ."
        )

    # 2. Parse Excel
    try:
        sheets = ExcelParser.read_all_sheets_as_dataframes(file_path)
    except Exception as e:
        logger.error(f"Failed to parse Excel workbook: {e}")
        return SandboxResponse(
            success=False,
            stdout="",
            charts=[],
            error=f"Lỗi khi nạp workbook Excel: {str(e)}"
        )

    # 3. Execute in PandasSandbox
    try:
        exec_result = PandasSandbox.execute(request.code, sheets)
    except Exception as e:
        logger.error(f"Error during sandbox code execution: {e}")
        return SandboxResponse(
            success=False,
            stdout="",
            charts=[],
            error=str(e)
        )

    # 4. Serialize charts (safely handle numpy types)
    chart_dicts = []
    for fig in exec_result.get("figures", []):
        try:
            chart_dicts.append(json.loads(fig.to_json()))
        except Exception as ce:
            logger.error(f"Failed to serialize plotly figure to dict: {ce}")

    # 5. Format returned value
    res_val = None
    ret = exec_result.get("result")
    if ret is not None:
        if isinstance(ret, (pd.DataFrame, pd.Series)):
            res_val = ret.head(10).to_string()
        else:
            res_val = str(ret)

    return SandboxResponse(
        success=exec_result.get("success", False),
        stdout=exec_result.get("stdout", ""),
        result=res_val,
        charts=chart_dicts,
        error=exec_result.get("error")
    )

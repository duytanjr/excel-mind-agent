import pytest
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from unittest.mock import AsyncMock, MagicMock

from backend.app.tools.sandbox import PandasSandbox
from backend.app.agents.chat_agent import ChatAgent


def test_pandas_sandbox_security_validation():
    # 1. Test safe code
    safe_code = """
df = sheets['Sales']
result = df.groupby('Product')['Revenue'].sum()
print("Success")
result
"""
    is_safe, err = PandasSandbox.validate_code(safe_code)
    assert is_safe is True
    assert err is None

    # 2. Test forbidden import
    unsafe_import = "import os"
    is_safe, err = PandasSandbox.validate_code(unsafe_import)
    assert is_safe is False
    assert "Import" in err

    # 3. Test forbidden import from
    unsafe_import_from = "from sys import exit"
    is_safe, err = PandasSandbox.validate_code(unsafe_import_from)
    assert is_safe is False
    assert "ImportFrom" in err

    # 4. Test forbidden open/file access
    unsafe_open = "open('temp.txt', 'w').write('hack')"
    is_safe, err = PandasSandbox.validate_code(unsafe_open)
    assert is_safe is False
    assert "open" in err or "write" in err

    # 5. Test dangerous attribute access
    unsafe_attr = "df.__class__.__subclasses__()"
    is_safe, err = PandasSandbox.validate_code(unsafe_attr)
    assert is_safe is False
    assert "__subclasses__" in err or "sensitive" in err.lower() or "nhạy cảm" in err


def test_pandas_sandbox_execution():
    # Setup test dataframe
    sheets = {
        "Sales": pd.DataFrame({
            "Product": ["Laptop", "Mouse", "Laptop", "Keyboard"],
            "Revenue": [1200.0, 50.0, 1200.0, 80.0]
        })
    }

    # 1. Safe computation and expression return
    code = """
df = sheets['Sales']
df['Revenue'].sum()
"""
    result = PandasSandbox.execute(code, sheets)
    assert result["success"] is True
    assert result["result"] == 2530.0
    assert result["error"] is None

    # 2. Print statement capture
    code_print = """
df = sheets['Sales']
print("Hello sandbox")
total = df['Revenue'].mean()
print(f"Total mean is {total}")
total
"""
    result_print = PandasSandbox.execute(code_print, sheets)
    assert result_print["success"] is True
    assert "Hello sandbox" in result_print["stdout"]
    assert "Total mean is 632.5" in result_print["stdout"]
    assert result_print["result"] == 632.5

    # 3. Execution failure handling
    code_error = "sheets['Sales']['NonExistent'].mean()"
    result_err = PandasSandbox.execute(code_error, sheets)
    assert result_err["success"] is False
    assert "Lỗi thực thi" in result_err["error"]

    # 4. Plotly figure capture
    code_plotly = """
df = sheets['Sales']
fig = px.bar(df, x='Product', y='Revenue')
"""
    result_plotly = PandasSandbox.execute(code_plotly, sheets)
    assert result_plotly["success"] is True
    assert len(result_plotly["figures"]) == 1
    assert isinstance(result_plotly["figures"][0], go.Figure)


def test_chat_agent_schema_generation():
    agent = ChatAgent()
    sheets = {
        "Products": pd.DataFrame({
            "ProductID": ["P001", "P002"],
            "Price": [100.0, 200.0]
        })
    }
    schema = agent.generate_compressed_schema(sheets)
    
    assert "Products" in schema
    assert "ProductID" in schema
    assert "Price" in schema
    assert "dòng" in schema or "cột" in schema


@pytest.mark.asyncio
async def test_chat_agent_react_loop_mocked():
    agent = ChatAgent()
    
    # 1. Setup mock LLM responses
    # First response: Call tool to sum Revenue
    first_llm_response = MagicMock()
    first_llm_response.content = """
Thought: Tôi cần tính tổng doanh thu từ sheet Sales.
Action: execute_code
Action Input:
```python
sheets['Sales']['Revenue'].sum()
```
"""
    
    # Second response: Give final answer
    second_llm_response = MagicMock()
    second_llm_response.content = """
Thought: Tôi đã thấy tổng doanh thu là 2530. Tôi sẽ trả lời người dùng.
Final Answer: Kính chào quý khách, tổng doanh thu của công ty thu được từ các sản phẩm là **2,530.0 USD**. Đây là một chỉ số kinh doanh khả quan đóng góp chính từ dòng sản phẩm Laptop.
"""

    mock_llm = AsyncMock()
    mock_llm.ainvoke.side_effect = [first_llm_response, second_llm_response]
    agent.llm = mock_llm

    # 2. Setup mock data sheets
    sheets = {
        "Sales": pd.DataFrame({
            "Product": ["Laptop", "Mouse", "Laptop", "Keyboard"],
            "Revenue": [1200.0, 50.0, 1200.0, 80.0]
        })
    }

    # 3. Call process
    answer, figures, executed_codes = await agent.process(
        question="Tổng doanh thu là bao nhiêu?",
        sheets=sheets,
        chat_history=[]
    )

    # 4. Assertions
    assert "2,530.0 USD" in answer
    assert "Laptop" in answer
    assert len(figures) == 0  # No figure generated in this query
    assert len(executed_codes) == 1
    assert "sheets['Sales']['Revenue'].sum()" in executed_codes[0]
    
    # Verify mock LLM was invoked exactly twice
    assert mock_llm.ainvoke.call_count == 2

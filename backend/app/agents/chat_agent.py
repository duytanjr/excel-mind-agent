import logging
import re
from typing import Dict, Any, List, Tuple, Optional
import pandas as pd

from backend.app.config import settings
from backend.app.tools.sandbox import PandasSandbox
from backend.app.prompts.chat_prompts import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

class ChatAgent:
    """
    ExcelMind Q&A Chat Agent.
    Orchestrates the ReAct logic to query Excel data via Pandas sandbox and answer in Vietnamese.
    """

    def __init__(self):
        # Choose the LLM based on configured environment variables
        self.llm = self._init_llm()

    def _init_llm(self):
        """Initialize Chat model (Groq or OpenAI)"""
        if settings.GROQ_API_KEY:
            from langchain_groq import ChatGroq
            return ChatGroq(
                groq_api_key=settings.GROQ_API_KEY,
                model_name=settings.LLM_MODEL_GROQ,
                temperature=0.0  # Strict reasoning & coding
            )
        elif settings.OPENAI_API_KEY:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                openai_api_key=settings.OPENAI_API_KEY,
                model_name=settings.LLM_MODEL_OPENAI,
                temperature=0.0
            )
        else:
            # Fallback for testing/offline (mock or warning)
            logger.warning("No LLM API keys found (GROQ_API_KEY or OPENAI_API_KEY). ChatAgent will run in dry-run mode.")
            return None

    def generate_compressed_schema(self, sheets: Dict[str, pd.DataFrame], force_full: bool = False) -> str:
        """
        Generates a highly compressed, token-optimized Vietnamese schema description of the workbook.
        Omits 3-row data previews by default if there are multiple sheets or if force_full is False,
        saving up to 80% of prompt tokens.
        """
        lines = []
        use_ultra_compress = len(sheets) > 3 and not force_full
        
        for name, df in sheets.items():
            lines.append(f"- Sheet '{name}': {df.shape[0]} dòng, {df.shape[1]} cột")
            if use_ultra_compress:
                cols_str = ", ".join(f"'{c}'" for c in df.columns[:10])
                if len(df.columns) > 10:
                    cols_str += f" (và {len(df.columns) - 10} cột khác)"
                lines.append(f"  * Cột: [{cols_str}]")
            else:
                cols_list = []
                for col in df.columns:
                    cols_list.append(f"'{col}' ({df[col].dtype})")
                lines.append(f"  * Cột & kiểu dữ liệu: {', '.join(cols_list)}")
        return "\n".join(lines)

    async def summarize_conversation_history(self, chat_history: List[Dict[str, str]]) -> str:
        """
        Calls the LLM to generate a concise structured running memory summary of the conversation
        so far (discussing key topics, findings, and columns/variables of interest),
        compressing history to fit token constraints.
        """
        if self.llm is None or not chat_history:
            return ""
            
        history_str = ""
        for msg in chat_history:
            role = "User" if msg["role"] == "user" else "AI"
            history_str += f"{role}: {msg['content']}\n"
            
        summary_prompt = (
            "Bạn là trợ lý AI phân tích dữ liệu. Hãy đọc lịch sử trò chuyện dưới đây và viết một đoạn tóm tắt "
            "ngắn gọn, cô đọng bằng tiếng Việt (tối đa 150 từ) ghi nhận bối cảnh đàm thoại hiện tại bao gồm:\n"
            "1. Các sheet, cột dữ liệu hoặc chỉ số quan trọng mà người dùng đang quan tâm.\n"
            "2. Các kết quả phân tích chính hoặc phát hiện quan trọng đã thảo luận.\n"
            "3. Yêu cầu hoặc hướng đi phân tích tiếp theo được thống nhất.\n\n"
            "Mục tiêu là giúp AI ở các lượt chat sau hiểu được bối cảnh cốt lõi mà không cần nạp lại toàn bộ lịch sử tin nhắn dài.\n\n"
            f"LỊCH SỬ TRÒ CHUYỆN:\n{history_str}\n\n"
            "TÓM TẮT BỘ NHỚ ĐÀM THOẠI (VIẾT NGẮN GỌN, TRỰC TIẾP):"
        )
        
        try:
            from langchain_core.messages import HumanMessage
            resp = await self.llm.ainvoke([HumanMessage(content=summary_prompt)])
            return resp.content.strip()
        except Exception as e:
            logger.error(f"Failed to summarize history: {e}")
            return "Đàm thoại về phân tích dữ liệu Excel của người dùng."

    async def process(
        self,
        question: str,
        sheets: Dict[str, pd.DataFrame],
        chat_history: List[Dict[str, str]] = None,
        running_memory: Optional[str] = None,
        max_iterations: int = 5
    ) -> Tuple[str, List[Any]]:
        """
        Processes a user question, executing code in a sandbox as needed,
        and returns a final conversational answer plus any generated figures.
        """
        if chat_history is None:
            chat_history = []

        # 1. Generate token-optimized compressed schema info
        schema_desc = self.generate_compressed_schema(sheets)
        
        # 2. Build the system instruction and prompt context
        system_instruction = SYSTEM_PROMPT.format(schema_description=schema_desc)
        
        # 3. Assemble chat history into text context
        history_text = ""
        for msg in chat_history:
            role = "User" if msg["role"] == "user" else "AI"
            history_text += f"{role}: {msg['content']}\n"

        # Initialize conversation trace for the ReAct loop
        memory_context = ""
        if running_memory:
            memory_context = f"### TÓM TẮT BỐI CẢNH ĐÀM THOẠI TRƯỚC ĐÓ:\n{running_memory}\n\n"

        conversation_trace = (
            f"{system_instruction}\n\n"
            f"{memory_context}"
            f"### LỊCH SỬ TRÒ CHUYỆN GẦN ĐÂY:\n{history_text}\n"
            f"### YÊU CẦU MỚI NHẤT CỦA NGƯỜI DÙNG:\n"
            f"User: {question}\n\n"
            f"Hãy bắt đầu suy nghĩ và giải quyết yêu cầu trên."
        )

        collected_figures = []
        executed_codes = []
        iteration = 0

        # Dry-run check
        if self.llm is None:
            return (
                "Kính chào anh/chị, hiện tại hệ thống chưa được cấu hình API Key (Groq hoặc OpenAI) "
                "để kích hoạt Chat Agent. Vui lòng bổ sung khóa API vào file cấu hình để bắt đầu phân tích dữ liệu trực tiếp.",
                [],
                []
            )

        while iteration < max_iterations:
            iteration += 1
            logger.info(f"ChatAgent ReAct Loop - Iteration {iteration}")

            # Call the LLM with the complete context
            try:
                # We call the Chat LLM using a HumanMessage containing our complete plain text context.
                from langchain_core.messages import HumanMessage
                resp = await self.llm.ainvoke([HumanMessage(content=conversation_trace)])
                response_text = resp.content.strip()
            except Exception as e:
                logger.error(f"Failed to call LLM: {e}")
                return f"Đã xảy ra lỗi khi kết nối với mô hình AI: {str(e)}", [], []

            # Append the LLM response to our trace so it retains memory of its intermediate thoughts
            conversation_trace += f"\n{response_text}"

            # Check if LLM wants to execute code
            if "Action: execute_code" in response_text:
                # Extract code block between Action Input: ```python ... ```
                code_match = re.search(r"Action Input:\s*```python\n(.*?)\n```", response_text, re.DOTALL)
                
                if code_match:
                    code_to_run = code_match.group(1).strip()
                    logger.info(f"Executing sandbox code:\n{code_to_run}")
                    executed_codes.append(code_to_run)
                    
                    # Run the code
                    exec_result = PandasSandbox.execute(code_to_run, sheets)
                    
                    # Format observation
                    if exec_result["success"]:
                        stdout = exec_result["stdout"]
                        result = exec_result["result"]
                        
                        # Save figures
                        if exec_result["figures"]:
                            collected_figures.extend(exec_result["figures"])
                        
                        # Build output string
                        output_parts = []
                        if stdout:
                            output_parts.append(f"[Output Stream]:\n{stdout}")
                        if result is not None:
                            if isinstance(result, (pd.DataFrame, pd.Series)):
                                output_parts.append(f"[Returned Value]:\n{result.head(10).to_string()}")
                            else:
                                output_parts.append(f"[Returned Value]: {result}")
                        
                        if not output_parts:
                            output_parts.append("Mã chạy thành công nhưng không trả về giá trị biểu thức hay in ra màn hình.")
                            
                        observation_str = "\n".join(output_parts)
                    else:
                        # Execution failed (contains AST block or Runtime exception)
                        observation_str = f"Lỗi: {exec_result['error']}"

                    logger.info(f"Sandbox observation output:\n{observation_str}")
                    conversation_trace += f"\nObservation: {observation_str}"
                else:
                    conversation_trace += "\nObservation: Lỗi: Định dạng Action Input không hợp lệ. Vui lòng viết code Python nằm trong khối ```python ... ```."
            
            # Check if LLM has completed with Final Answer
            elif "Final Answer:" in response_text:
                # Extract the final answer content
                final_answer_match = re.search(r"Final Answer:\s*(.*)", response_text, re.DOTALL)
                if final_answer_match:
                    return final_answer_match.group(1).strip(), collected_figures, executed_codes
                else:
                    # Fallback in case of parsing anomaly
                    parts = response_text.split("Final Answer:")
                    return parts[-1].strip(), collected_figures, executed_codes
            else:
                if iteration == max_iterations:
                    return response_text, collected_figures, executed_codes
                
                # If LLM didn't call code and didn't write Final Answer, ask it to finalize or query.
                conversation_trace += "\nThought: Tôi cần đưa ra câu trả lời cuối cùng bằng tiếng Việt (Final Answer) hoặc thực thi code truy vấn dữ liệu (Action: execute_code)."

        # Return whatever trace we accumulated if we exceeded iterations
        return (
            "Hệ thống đã đạt giới hạn suy nghĩ tối đa. Dưới đây là kết quả tích lũy được:\n"
            f"{conversation_trace.split('### LỊCH SỬ TRÒ CHUYỆN:')[-1]}",
            collected_figures,
            executed_codes
        )

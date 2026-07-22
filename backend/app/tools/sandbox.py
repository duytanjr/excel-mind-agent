import ast
import io
import sys
from typing import Dict, Any, Tuple, Optional
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

class PandasSandbox:
    """
    A secure execution sandbox for Pandas and Plotly code.
    Validates code using AST to prevent execution of dangerous statements.
    """
    
    # Strictly limit builtins to safe mathematical and data operations
    SAFE_BUILTINS = {
        "abs": abs,
        "round": round,
        "sum": sum,
        "len": len,
        "list": list,
        "dict": dict,
        "set": set,
        "int": int,
        "float": float,
        "str": str,
        "bool": bool,
        "min": min,
        "max": max,
        "range": range,
        "enumerate": enumerate,
        "zip": zip,
        "any": any,
        "all": all,
        "sorted": sorted,
        "print": print,
        "isinstance": isinstance,
        "type": type,
    }

    # Allowed modules to be referenced in code (no import allowed in code, pre-loaded in locals)
    ALLOWED_MODULES = {
        "pd": pd,
        "np": np,
        "px": px,
        "go": go,
    }

    @classmethod
    def validate_code(cls, code: str) -> Tuple[bool, Optional[str]]:
        """
        Parses python code using AST and validates it against security constraints.
        Returns (is_safe, error_message).
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return False, f"Lỗi cú pháp (SyntaxError): {e}"

        # Blacklisted AST nodes that are dangerous
        forbidden_nodes = (
            ast.Import,
            ast.ImportFrom,
            ast.Try,
            ast.ExceptHandler,
            ast.With,
        )

        # Blacklisted variable names or attributes
        forbidden_names = {
            "eval", "exec", "compile", "open", "write", "read",
            "os", "sys", "subprocess", "shutil", "pathlib", "socket", "urllib", "requests"
        }

        for node in ast.walk(tree):
            # 1. Check node types
            if isinstance(node, forbidden_nodes):
                return False, f"Lệnh '{type(node).__name__}' bị cấm vì lý do bảo mật."
            
            # 2. Check dangerous attribute access (e.g. obj.__subclasses__ or obj.__globals__)
            if isinstance(node, ast.Attribute):
                if node.attr.startswith("_") or node.attr in forbidden_names:
                    return False, f"Truy cập thuộc tính nhạy cảm '{node.attr}' bị cấm."
            
            # 3. Check dangerous function/variable names
            if isinstance(node, ast.Name):
                if node.id in forbidden_names or node.id.startswith("_"):
                    return False, f"Sử dụng biến/hàm '{node.id}' bị cấm."

        return True, None

    @classmethod
    def execute(cls, code: str, sheets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """
        Executes code safely on the provided sheets dictionary.
        Returns execution stdout, last expression result, and generated plotly figures.
        """
        # Validate first
        is_safe, err_msg = cls.validate_code(code)
        if not is_safe:
            return {
                "success": False,
                "stdout": "",
                "result": None,
                "figures": [],
                "error": err_msg
            }

        # Setup standard output redirection
        stdout_buf = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = stdout_buf

        # Setup execution context
        exec_locals = {
            "sheets": sheets,
            "pd": pd,
            "np": np,
            "px": px,
            "go": go,
        }
        exec_globals = {
            "__builtins__": cls.SAFE_BUILTINS
        }

        try:
            # Parse the AST to extract the last statement
            tree = ast.parse(code)
            
            if not tree.body:
                sys.stdout = old_stdout
                return {
                    "success": True,
                    "stdout": "",
                    "result": None,
                    "figures": [],
                    "error": None
                }

            last_node = tree.body[-1]
            
            # If the last statement is an expression, we want to capture its value!
            # We can transform it: _result_val = <expression>
            has_expr = False
            if isinstance(last_node, ast.Expr):
                has_expr = True
                # Create a new Assign node: _result_val = last_node.value
                new_assign = ast.Assign(
                    targets=[ast.Name(id="_result_val", ctx=ast.Store())],
                    value=last_node.value
                )
                # Propagate line numbers
                ast.copy_location(new_assign, last_node)
                # Replace last statement
                tree.body[-1] = new_assign
                # Fix missing locations
                ast.fix_missing_locations(tree)

            # Compile and execute the transformed AST
            compiled_code = compile(tree, filename="<sandbox>", mode="exec")
            exec(compiled_code, exec_globals, exec_locals)

            # Restore stdout
            sys.stdout = old_stdout
            stdout_str = stdout_buf.getvalue()

            # Retrieve result if last statement was an expression
            result_val = exec_locals.get("_result_val") if has_expr else None

            # Collect any Plotly figures from local variables (deduplicate by object ID)
            figures = []
            seen_fig_ids = set()
            for name, val in exec_locals.items():
                if isinstance(val, go.Figure) and id(val) not in seen_fig_ids:
                    figures.append(val)
                    seen_fig_ids.add(id(val))

            # Convert numpy/pandas types inside result to python native if possible
            if isinstance(result_val, (pd.DataFrame, pd.Series)):
                pass
            elif isinstance(result_val, (np.integer, np.floating)):
                result_val = result_val.item()

            return {
                "success": True,
                "stdout": stdout_str,
                "result": result_val,
                "figures": figures,
                "error": None
            }

        except Exception as e:
            # Restore stdout on error
            sys.stdout = old_stdout
            return {
                "success": False,
                "stdout": stdout_buf.getvalue(),
                "result": None,
                "figures": [],
                "error": f"Lỗi thực thi (RuntimeError): {str(e)}"
            }

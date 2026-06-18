"""
Excel Parser Service

Reads .xlsx/.xls files and extracts metadata:
- Sheet names and structure
- Column names and data types (auto-detect)
- Sample rows for preview
- Basic statistics (nulls, duplicates)
- Header row detection

Output: Structured dictionary for downstream agents
"""

import logging
from typing import Dict, List, Any, Optional, Tuple, Union
from pathlib import Path
from io import BytesIO

import pandas as pd
import openpyxl
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)


class ExcelParser:
    """
    Parse Excel files and extract structured metadata.
    
    Supports both .xlsx (openpyxl) and .xls (xlrd via pandas)
    """
    
    SUPPORTED_FORMATS = (".xlsx", ".xls")
    DEFAULT_HEADER_ROW = 0
    DEFAULT_SAMPLE_SIZE = 5
    
    def __init__(
        self,
        file_path: str,
        encoding: str = "utf-8",
        auto_detect_header: bool = True,
    ):
        """
        Initialize parser.
        
        Args:
            file_path: Path to Excel file
            encoding: Encoding for .xls files
            auto_detect_header: Auto-detect header row
        """
        self.file_path = Path(file_path)
        self.encoding = encoding
        self.auto_detect_header = auto_detect_header
        
        # Validate file
        if not self.file_path.exists():
            raise FileNotFoundError(f"File not found: {self.file_path}")
        
        if self.file_path.suffix.lower() not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format: {self.file_path.suffix}. "
                f"Supported: {self.SUPPORTED_FORMATS}"
            )
            
        # Preprocess merged cells
        self.file_source, self.has_merged_cells = self._preprocess_merged_cells(self.file_path)
    
    def parse(self) -> Dict[str, Any]:
        """
        Parse Excel file and return structured metadata.
        
        Returns:
            Dict with keys:
            - file_name: Original filename
            - file_size_kb: File size
            - sheets: List of sheet data (each with name, shape, dtypes, etc.)
            - total_sheets: Number of sheets
            - parsed_at: Timestamp
            
        Raises:
            ValueError: Invalid Excel file
            Exception: Parsing errors
        """
        logger.info(f"Parsing Excel file: {self.file_path}")
        
        try:
            # Get basic file info
            file_size_kb = self.file_path.stat().st_size / 1024
            
            # Get sheet names
            sheet_names = self._get_sheet_names()
            
            # Parse each sheet
            sheets_data = []
            for sheet_name in sheet_names:
                sheet_data = self._parse_sheet(sheet_name)
                sheets_data.append(sheet_data)
            
            result = {
                "file_name": self.file_path.name,
                "file_size_kb": round(file_size_kb, 2),
                "sheets": sheets_data,
                "total_sheets": len(sheets_data),
                "parsed_at": pd.Timestamp.now().isoformat(),
            }
            
            logger.info(f"Successfully parsed {len(sheets_data)} sheets")
            return result
            
        except Exception as e:
            logger.error(f"Failed to parse Excel file: {e}")
            raise
    
    def _preprocess_merged_cells(self, file_path: Path) -> Tuple[Union[Path, BytesIO], bool]:
        """
        Preprocesses Excel file by unmerging all merged cells and filling them
        with the value of the top-left cell.
        
        Only works for .xlsx files.
        """
        if file_path.suffix.lower() != ".xlsx":
            return file_path, False
            
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
            
            # Check if there are any merged cells in any sheet
            has_merged = False
            for name in wb.sheetnames:
                if len(wb[name].merged_cells.ranges) > 0:
                    has_merged = True
                    break
                    
            if not has_merged:
                wb.close()
                return file_path, False
                
            logger.info("Detecting merged cells in workbook. Unmerging and filling values...")
            for name in wb.sheetnames:
                ws = wb[name]
                # Copy the list of merged cell ranges because unmerging alters the collection
                merged_ranges = list(ws.merged_cells.ranges)
                for m_range in merged_ranges:
                    # Get value of the top-left cell
                    top_left_value = ws.cell(row=m_range.min_row, column=m_range.min_col).value
                    ws.unmerge_cells(str(m_range))
                    
                    # Fill the entire range with top-left value
                    for row in range(m_range.min_row, m_range.max_row + 1):
                        for col in range(m_range.min_col, m_range.max_col + 1):
                            ws.cell(row=row, column=col).value = top_left_value
                            
            buffer = BytesIO()
            wb.save(buffer)
            wb.close()
            buffer.seek(0)
            logger.info("Successfully unmerged and filled all merged cells in memory.")
            return buffer, True
            
        except Exception as e:
            logger.warning(f"Failed to preprocess merged cells, falling back to raw file: {e}")
            return file_path, False

    def _get_sheet_names(self) -> List[str]:
        """
        Get all sheet names from Excel file.
        
        Returns:
            List of sheet names in order
        """
        file_suffix = self.file_path.suffix.lower()
        
        if file_suffix == ".xlsx":
            wb = openpyxl.load_workbook(self.file_source, data_only=True)
            sheet_names = wb.sheetnames
            wb.close()
            if hasattr(self.file_source, "seek"):
                self.file_source.seek(0)
        else:  # .xls
            xls = pd.ExcelFile(self.file_source)
            sheet_names = xls.sheet_names
            if hasattr(self.file_source, "seek"):
                self.file_source.seek(0)
        
        return sheet_names
    
    def _parse_sheet(self, sheet_name: str) -> Dict[str, Any]:
        """
        Parse single sheet.
        
        Args:
            sheet_name: Name of sheet to parse
            
        Returns:
            Dict with sheet metadata and sample data
        """
        logger.info(f"Parsing sheet: {sheet_name}")
        
        # Read sheet
        df = pd.read_excel(
            self.file_source,
            sheet_name=sheet_name,
            nrows=1000,  # Limit rows for large files
        )
        if hasattr(self.file_source, "seek"):
            self.file_source.seek(0)
        
        # Auto-detect header if needed
        header_row = self.DEFAULT_HEADER_ROW
        if self.auto_detect_header:
            header_row = self._detect_header_row(self.file_source, sheet_name)
            if header_row > 0:
                df = pd.read_excel(
                    self.file_source,
                    sheet_name=sheet_name,
                    header=header_row,
                    nrows=1000,
                )
                if hasattr(self.file_source, "seek"):
                    self.file_source.seek(0)
        
        # Basic metadata
        shape = df.shape
        columns = df.columns.tolist()
        
        # Detect data types
        dtypes = self._detect_dtypes(df)
        
        # Get sample rows (first few rows)
        sample_rows = df.head(self.DEFAULT_SAMPLE_SIZE).to_dict(orient="records")
        
        # Null statistics
        null_counts = df.isnull().sum().to_dict()
        null_percentages = (df.isnull().sum() / len(df) * 100).round(2).to_dict()
        
        # Duplicate rows
        duplicate_rows = df.duplicated().sum()
        
        sheet_data = {
            "name": sheet_name,
            "shape": {
                "rows": shape[0],
                "columns": shape[1],
            },
            "columns": columns,
            "header_row": header_row,
            "dtypes": dtypes,
            "sample_rows": sample_rows,
            "null_counts": null_counts,
            "null_percentages": null_percentages,
            "duplicate_rows": int(duplicate_rows),
            "memory_usage_kb": round(df.memory_usage(deep=True).sum() / 1024, 2),
        }
        
        logger.info(f"Sheet '{sheet_name}' parsed: {shape[0]} rows x {shape[1]} columns")
        return sheet_data
    
    def _detect_header_row(self, file_path: Path, sheet_name: str) -> int:
        """
        Auto-detect header row position.
        
        Heuristic:
        - If first row contains text and mixed types, likely header
        - If first row contains mostly numbers, might be data
        
        Args:
            file_path: Path to Excel file
            sheet_name: Sheet name
            
        Returns:
            Header row index (0-based)
        """
        # Read first few rows without header
        df_preview = pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            header=None,
            nrows=5,
        )
        
        # Check first row - if it looks like header (text-heavy, no numbers)
        first_row = df_preview.iloc[0]
        text_count = sum(1 for val in first_row if isinstance(val, str))
        
        # If first row has mostly text, assume it's header
        if text_count >= len(first_row) * 0.5:
            return 0
        
        # Otherwise, check second row
        if len(df_preview) > 1:
            second_row = df_preview.iloc[1]
            text_count = sum(1 for val in second_row if isinstance(val, str))
            if text_count >= len(second_row) * 0.5:
                return 1
        
        # Default to first row
        return 0
    
    def _detect_dtypes(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        Detect and map pandas dtypes to human-readable format.
        
        Args:
            df: Pandas DataFrame
            
        Returns:
            Dict mapping column names to type strings
        """
        dtype_map = {}
        
        for col in df.columns:
            dtype = df[col].dtype
            
            # Map pandas dtype to readable format
            if pd.api.types.is_integer_dtype(dtype):
                readable_dtype = "integer"
            elif pd.api.types.is_float_dtype(dtype):
                readable_dtype = "float"
            elif pd.api.types.is_bool_dtype(dtype):
                readable_dtype = "boolean"
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                readable_dtype = "datetime"
            elif pd.api.types.is_object_dtype(dtype):
                # Check if it's actually date/time or text
                sample = df[col].dropna().iloc[0] if len(df[col].dropna()) > 0 else None
                if isinstance(sample, str):
                    readable_dtype = "text"
                elif sample is None:
                    readable_dtype = "unknown"
                else:
                    readable_dtype = "object"
            else:
                readable_dtype = str(dtype)
            
            dtype_map[col] = readable_dtype
        
        return dtype_map
    
    @staticmethod
    def read_sheet_as_dataframe(
        file_path: str,
        sheet_name: Union[str, int] = 0,
        header: int = 0,
        nrows: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Read specific sheet as DataFrame (utility method).
        Supports merged cells automatically.
        
        Args:
            file_path: Path to Excel file
            sheet_name: Sheet name or index
            header: Row to use as header
            nrows: Max rows to read
            
        Returns:
            Pandas DataFrame
        """
        # Instantiate ExcelParser to leverage unmerge and fill logic
        path = Path(file_path)
        parser = ExcelParser(str(path))
        
        # If sheet_name is index (int), resolve it to sheet name
        if isinstance(sheet_name, int):
            sheet_names = parser._get_sheet_names()
            if 0 <= sheet_name < len(sheet_names):
                sheet_name = sheet_names[sheet_name]
            else:
                raise IndexError(f"Sheet index {sheet_name} out of range.")
                
        df = pd.read_excel(
            parser.file_source,
            sheet_name=sheet_name,
            header=header,
            nrows=nrows,
        )
        if hasattr(parser.file_source, "seek"):
            parser.file_source.seek(0)
        return df

    @staticmethod
    def read_all_sheets_as_dataframes(file_path: str) -> Dict[str, pd.DataFrame]:
        """
        Reads all sheets in the Excel workbook as DataFrames and returns a dict mapping
        sheet name to DataFrame.
        """
        parser = ExcelParser(str(file_path))
        sheet_names = parser._get_sheet_names()
        sheets = {}
        for name in sheet_names:
            sheets[name] = ExcelParser.read_sheet_as_dataframe(file_path, name)
        return sheets


def parse_excel_file(file_path: str) -> Dict[str, Any]:
    """
    Convenience function to parse Excel file.
    
    Args:
        file_path: Path to Excel file
        
    Returns:
        Parsed metadata dictionary
    """
    parser = ExcelParser(file_path)
    return parser.parse()

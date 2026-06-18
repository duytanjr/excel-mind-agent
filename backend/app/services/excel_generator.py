"""
Excel Generator Service - Format and style Excel workbooks into highly professional,
business-ready sheets with auto-filters, elegant fonts, zebra striping, and an Executive Dashboard.
"""

import os
import logging
from datetime import datetime
from typing import Dict, Any, List
import pandas as pd
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from backend.app.config import settings

logger = logging.getLogger(__name__)


class ExcelGenerator:
    """
    Formats raw dataframes into a premium styled Excel Workbook (.xlsx)
    equipped with professional colors, proper column auto-sizing, and AutoFilters.
    """

    COLOR_PRIMARY_HEX = "1E3C72"  # Corporate Navy
    COLOR_SECONDARY_HEX = "475569"  # Slate Grey
    COLOR_BG_LIGHT_HEX = "F8FAFC"  # Light background

    @classmethod
    def generate(
        cls,
        analysis_id: str,
        results: Dict[str, Any],
        sheets: Dict[str, pd.DataFrame],
        company_name: str = "Công ty Cổ phần ExcelMind",
        reporting_period: str = "Quý 1/2026"
    ) -> str:
        """
        Creates a gorgeous, fully formatted, filtered Excel sheet.
        """
        os.makedirs(settings.REPORT_DIR, exist_ok=True)
        xlsx_filename = f"analysis_report_{analysis_id}.xlsx"
        xlsx_filepath = os.path.join(settings.REPORT_DIR, xlsx_filename)

        wb = Workbook()
        
        # Remove default sheet to make room for our custom sheets
        if "Sheet" in wb.sheetnames:
            wb.remove(wb["Sheet"])

        # 1. Add "Executive Dashboard" Cover Page
        cls._create_dashboard_sheet(wb, results, company_name, reporting_period)

        # 2. Add styled data sheets
        for sheet_name, df in sheets.items():
            cls._create_data_sheet(wb, sheet_name, df)

        wb.save(xlsx_filepath)
        logger.info(f"Smart Excel generated successfully at: {xlsx_filepath}")
        return xlsx_filepath

    @classmethod
    def _create_dashboard_sheet(
        cls,
        wb: Workbook,
        results: Dict[str, Any],
        company_name: str,
        reporting_period: str
    ):
        """
        Creates the gorgeous cover page & dashboard sheet.
        """
        ws = wb.create_sheet(title="Tổng Quan Dashboard")
        ws.views.sheetView[0].showGridLines = True

        # Styles
        font_title = Font(name="Arial", size=18, bold=True, color=cls.COLOR_PRIMARY_HEX)
        font_subtitle = Font(name="Arial", size=11, italic=True, color=cls.COLOR_SECONDARY_HEX)
        font_header = Font(name="Arial", size=11, bold=True, color="FFFFFF")
        font_bold = Font(name="Arial", size=10, bold=True)
        font_normal = Font(name="Arial", size=10)
        
        fill_navy = PatternFill(start_color=cls.COLOR_PRIMARY_HEX, end_color=cls.COLOR_PRIMARY_HEX, fill_type="solid")
        fill_light = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

        thin_border = Border(
            left=Side(style='thin', color="CBD5E1"),
            right=Side(style='thin', color="CBD5E1"),
            top=Side(style='thin', color="CBD5E1"),
            bottom=Side(style='thin', color="CBD5E1")
        )

        # 1. Title Block
        ws.merge_cells("A2:D2")
        ws["A2"] = "EXCELMIND AI — BÁO CÁO PHÂN TÍCH DOANH NGHIỆP"
        ws["A2"].font = font_title
        ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 30

        ws.merge_cells("A3:D3")
        ws["A3"] = "Báo cáo tổng hợp số liệu kỹ thuật & rủi ro vận hành"
        ws["A3"].font = font_subtitle
        ws["A3"].alignment = Alignment(horizontal="center", vertical="center")

        # 2. Metadata Table
        ws["A5"] = "THÔNG TIN BÁO CÁO"
        ws["A5"].font = Font(name="Arial", size=11, bold=True, color=cls.COLOR_PRIMARY_HEX)
        
        metadata = [
            ("Doanh nghiệp", company_name),
            ("Kỳ báo cáo", reporting_period),
            ("Ngày thực hiện", datetime.now().strftime("%d/%m/%Y %H:%M:%S")),
            ("Hệ thống phân tích", "ExcelMind Agent v0.1.0 (Llama 3.3)")
        ]

        for i, (label, val) in enumerate(metadata):
            row_idx = 6 + i
            ws.cell(row=row_idx, column=1, value=label).font = font_bold
            ws.cell(row=row_idx, column=1).fill = fill_light
            ws.cell(row=row_idx, column=1).border = thin_border
            
            ws.cell(row=row_idx, column=2, value=val).font = font_normal
            ws.cell(row=row_idx, column=2).border = thin_border
            ws.merge_cells(start_row=row_idx, start_column=2, end_row=row_idx, end_column=4)

        # 3. KPI Summary
        ws["A12"] = "CHỈ SỐ SỨC KHỎE DỮ LIỆU"
        ws["A12"].font = Font(name="Arial", size=11, bold=True, color=cls.COLOR_PRIMARY_HEX)

        sheets_data = results.get("sheets", {})
        total_sheets = results.get("total_sheets", len(sheets_data))
        avg_score = round(sum(s.get("quality_score", 100) for s in sheets_data.values()) / len(sheets_data)) if sheets_data else 100
        
        # Count outliers
        total_outliers = 0
        for sheet_profile in sheets_data.values():
            anomalies = sheet_profile.get("anomalies", {})
            outliers = anomalies.get("outliers", {}) if isinstance(anomalies, dict) else {}
            for col_meta in outliers.values():
                total_outliers += col_meta.get("count", 0)

        kpis = [
            ("Tổng số Bảng tính (Sheets)", total_sheets),
            ("Chất lượng Dữ liệu Trung bình", f"{avg_score} / 100"),
            ("Tổng số Điểm Dị biệt (Outliers)", f"{total_outliers} phát hiện"),
            ("Trạng thái", "Sẵn sàng khai thác" if avg_score >= 80 else "Cần chuẩn hóa")
        ]

        for i, (label, val) in enumerate(kpis):
            row_idx = 13 + i
            ws.cell(row=row_idx, column=1, value=label).font = font_bold
            ws.cell(row=row_idx, column=1).fill = fill_light
            ws.cell(row=row_idx, column=1).border = thin_border
            
            ws.cell(row=row_idx, column=2, value=val).font = font_normal
            ws.cell(row=row_idx, column=2).border = thin_border
            ws.merge_cells(start_row=row_idx, start_column=2, end_row=row_idx, end_column=4)

        # Adjust columns for beautiful layout
        ws.column_dimensions['A'].width = 30
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 20
        ws.column_dimensions['D'].width = 20

    @classmethod
    def _create_data_sheet(cls, wb: Workbook, sheet_name: str, df: pd.DataFrame):
        """
        Creates a beautifully styled Excel Table sheet with AutoFilters enabled.
        """
        # Truncate sheet name if too long (max 31 chars)
        ws_title = sheet_name[:30]
        ws = wb.create_sheet(title=ws_title)
        ws.views.sheetView[0].showGridLines = True

        # Styles
        font_normal = Font(name="Arial", size=10)
        font_bold = Font(name="Arial", size=10, bold=True)
        
        # Write Column Headers
        headers = df.columns.tolist()
        ws.append(headers)
        
        # Format Header row
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font = font_bold

        # Write Data Rows
        for r_idx, row in enumerate(df.itertuples(index=False), start=2):
            row_values = []
            for val in row:
                # Handle pandas NaN/NaT
                if pd.isnull(val):
                    row_values.append("")
                else:
                    row_values.append(val)
            ws.append(row_values)

            # Format cells & number format
            for col_num, val in enumerate(row_values, start=1):
                cell = ws.cell(row=r_idx, column=col_num)
                cell.font = font_normal

                # Formatting numbers elegantly
                if isinstance(val, (int, float)):
                    # If it's a floating point currency or high values, format with thousands separator
                    if abs(val) > 1000:
                        cell.number_format = '#,##0'
                    elif isinstance(val, float):
                        cell.number_format = '0.00'

        # Convert to Excel Table (Enables AutoFilters, Header styling, Zebra row colors automatically)
        max_row = max(ws.max_row, 2)  # Avoid table with 0 rows
        max_col = ws.max_column
        ref_range = f"A1:{get_column_letter(max_col)}{max_row}"
        
        # Clean sheet name for table identifier (must contain no spaces)
        safe_table_name = "".join(c for c in sheet_name if c.isalnum())[:20]
        if not safe_table_name:
            safe_table_name = "TableSheet"
        
        # Generate unique table name by adding index if collision happens
        table_index = 1
        final_table_name = f"{safe_table_name}_{table_index}"
        while final_table_name in ws.parent.sheetnames:
            table_index += 1
            final_table_name = f"{safe_table_name}_{table_index}"

        try:
            tab = Table(displayName=final_table_name, ref=ref_range)
            # TableStyleMedium9: Professional Corporate Navy theme
            style = TableStyleInfo(
                name="TableStyleMedium9",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            tab.tableStyleInfo = style
            ws.add_table(tab)
        except Exception as e:
            # Fallback to manual Autofilter if table creation fails
            logger.warning(f"Failed to create Excel Table: {e}. Falling back to standard Autofilter.")
            ws.auto_filter.ref = ref_range

        # Auto-fit columns to avoid truncated fields or ### errors
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            
            # Check length of values in cells
            for cell in col:
                val_str = str(cell.value or '')
                if len(val_str) > max_len:
                    max_len = len(val_str)
            
            # Set fitted width plus margin
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

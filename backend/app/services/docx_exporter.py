"""
Docx Exporter Service - Generate highly professional Microsoft Word (.docx) reports
from Excel data analysis profiling results.
"""

import os
import logging
from datetime import datetime
from typing import Dict, Any, List

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

from backend.app.config import settings

logger = logging.getLogger(__name__)


class DocxExporter:
    """
    Service for generating executive Word reports with structured formatting,
    custom color schemes, embedded charts, styled data tables, and headers/footers.
    """

    # Brand Colors (Hex and RGB)
    COLOR_PRIMARY_HEX = "1E3C72"      # Corporate Navy
    COLOR_SECONDARY_HEX = "475569"    # Slate Grey
    COLOR_ACCENT_HEX = "22D3EE"       # Teal
    COLOR_BG_LIGHT_HEX = "F8FAFC"     # Light background for tables
    COLOR_BORDER_HEX = "CBD5E1"       # Subtle border gray

    COLOR_PRIMARY_RGB = RGBColor(30, 60, 114)
    COLOR_SECONDARY_RGB = RGBColor(71, 85, 105)
    COLOR_DARK_TEXT_RGB = RGBColor(30, 41, 59)
    COLOR_LIGHT_MUTED_RGB = RGBColor(148, 163, 184)

    @staticmethod
    def set_cell_background(cell, hex_color: str):
        """Sets the background shading of a table cell."""
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
        cell._tc.get_or_add_tcPr().append(shd)

    @staticmethod
    def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
        """Sets the internal padding (margins) of a table cell (in dxa)."""
        tcPr = cell._tc.get_or_add_tcPr()
        tcMar = OxmlElement('w:tcMar')
        for margin_name, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
            node = OxmlElement(f'w:{margin_name}')
            node.set(qn('w:w'), str(val))
            node.set(qn('w:type'), 'dxa')
            tcMar.append(node)
        tcPr.append(tcMar)

    @staticmethod
    def add_page_number(run):
        """Inserts a dynamic PAGE number field in a footer run."""
        fldChar1 = OxmlElement('w:fldChar')
        fldChar1.set(qn('w:fldCharType'), 'begin')
        instrText = OxmlElement('w:instrText')
        instrText.set(qn('xml:space'), 'preserve')
        instrText.text = "PAGE"
        fldChar2 = OxmlElement('w:fldChar')
        fldChar2.set(qn('w:fldCharType'), 'separate')
        fldChar3 = OxmlElement('w:fldChar')
        fldChar3.set(qn('w:fldCharType'), 'end')
        
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar2)
        run._r.append(fldChar3)

    @classmethod
    def generate_static_chart(cls, sheet_name: str, profile_data: Dict[str, Any], output_dir: str) -> str:
        """
        Generates a beautiful static PNG chart based on numeric columns in the sheet
        and saves it to output_dir. Returns the filepath.
        """
        try:
            numeric_cols = profile_data.get("numeric_columns", {})
            if not numeric_cols:
                return ""

            # Pick the column with the highest variance/interesting distribution or just the first numeric column
            col_name = list(numeric_cols.keys())[0]
            col_stats = numeric_cols[col_name]
            
            # Since we only have statistics in the metadata, we will generate a stylized summary chart:
            # A bullet/gauge style chart or a vertical column chart of mean/min/max
            fig, ax = plt.subplots(figsize=(6, 3))
            
            stats_keys = ["Min", "25%", "Median", "75%", "Max"]
            stats_vals = [
                col_stats.get("min", 0),
                col_stats.get("25%", 0),
                col_stats.get("50%", 0),
                col_stats.get("75%", 0),
                col_stats.get("max", 0)
            ]
            
            # Modern styling
            sns.set_theme(style="whitegrid")
            bars = ax.bar(stats_keys, stats_vals, color=f"#{cls.COLOR_PRIMARY_HEX}", width=0.5)
            
            # Highlight median/50% bar
            bars[2].set_color(f"#{cls.COLOR_SECONDARY_HEX}")
            
            ax.set_title(f"Tóm tắt Chỉ số Phân phối: {col_name}", fontsize=11, fontweight='bold', color=f"#{cls.COLOR_PRIMARY_HEX}")
            ax.set_ylabel("Giá trị", fontsize=9, color=f"#{cls.COLOR_SECONDARY_HEX}")
            ax.tick_params(labelsize=9)
            
            # Draw actual values on top of bars
            for bar in bars:
                height = bar.get_height()
                ax.annotate(f'{height:,.1f}' if height < 1000000 else f'{height/1000000:,.1f}M',
                            xy=(bar.get_x() + bar.get_width() / 2, height),
                            xytext=(0, 3),  # 3 points vertical offset
                            textcoords="offset points",
                            ha='center', va='bottom', fontsize=8)

            plt.tight_layout()
            chart_path = os.path.join(output_dir, f"chart_{sheet_name}_{col_name}.png")
            fig.savefig(chart_path, dpi=200)
            plt.close(fig)
            return chart_path
        except Exception as e:
            logger.error(f"Failed to generate static chart for sheet {sheet_name}: {e}", exc_info=True)
            return ""

    @classmethod
    def export(cls, analysis_id: str, results: Dict[str, Any]) -> str:
        """
        Creates a gorgeous Word Document from the analysis results and saves it.
        """
        os.makedirs(settings.REPORT_DIR, exist_ok=True)
        docx_filename = f"analysis_report_{analysis_id}.docx"
        docx_filepath = os.path.join(settings.REPORT_DIR, docx_filename)

        doc = Document()
        
        # 1. Page Margins Setup
        for section in doc.sections:
            section.top_margin = Inches(1.0)
            section.bottom_margin = Inches(1.0)
            section.left_margin = Inches(1.0)
            section.right_margin = Inches(1.0)

        # 2. Configure Default Font Style
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Arial'
        font.size = Pt(11)
        font.color.rgb = cls.COLOR_DARK_TEXT_RGB

        # 3. Create Elegant Cover Page
        cls._create_cover_page(doc, results)
        
        # Add Page Break after cover page
        doc.add_page_break()

        # 4. Configure Headers and Footers for subsequent pages
        cls._setup_headers_footers(doc, results)

        # 5. Executive Summary Section
        cls._add_executive_summary(doc, results)

        # 5.1 Business Risks & Recommendations Section
        cls._add_business_risks(doc, results)

        # 6. Data Profiling & Sheets Overview
        cls._add_sheets_profiling(doc, results)

        # 7. Multi-Sheet Relationships Section
        cls._add_relationships_section(doc, results)

        # 8. Save and Return File Path
        doc.save(docx_filepath)
        logger.info(f"Report DOCX generated successfully at: {docx_filepath}")
        return docx_filepath

    @classmethod
    def _create_cover_page(cls, doc, results: Dict[str, Any]):
        """Generates an elegant, corporate cover page."""
        # Top space
        for _ in range(3):
            doc.add_paragraph()

        # Company Name Accent Bar
        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.LEFT
        company_name = results.get("company_name", "Công ty Cổ phần ExcelMind")
        run_sub = p_sub.add_run(company_name.upper())
        run_sub.font.size = Pt(12)
        run_sub.font.bold = True
        run_sub.font.color.rgb = cls.COLOR_SECONDARY_RGB

        # Title
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_before = Pt(6)
        p_title.paragraph_format.space_after = Pt(24)
        reporting_period = results.get("reporting_period", "Quý 1/2026")
        run_title = p_title.add_run(f"BÁO CÁO PHÂN TÍCH DOANH NGHIỆP\n{reporting_period.upper()}")
        run_title.font.size = Pt(28)
        run_title.font.bold = True
        run_title.font.color.rgb = cls.COLOR_PRIMARY_RGB

        # Subtitle / Description
        p_desc = doc.add_paragraph()
        p_desc.paragraph_format.space_after = Pt(48)
        file_metadata = results.get("file_metadata", {})
        filename = file_metadata.get("filename", "Dữ liệu Excel")
        run_desc = p_desc.add_run(
            f"Phân tích chuyên sâu cấu trúc số liệu, rủi ro kinh doanh thực tế, "
            f"phát hiện bất thường và tìm kiếm các liên kết đa chiều trên tệp tin '{filename}'."
        )
        run_desc.font.size = Pt(12)
        run_desc.italic = True

        # Divider Line
        p_div = doc.add_paragraph()
        run_div = p_div.add_run("―" * 45)
        run_div.font.color.rgb = cls.COLOR_LIGHT_MUTED_RGB

        # Cover metadata
        p_meta = doc.add_paragraph()
        p_meta.paragraph_format.space_before = Pt(36)
        
        run_meta = p_meta.add_run("Doanh nghiệp: ")
        run_meta.font.bold = True
        p_meta.add_run(f"{company_name}\n")
        
        run_meta_period = p_meta.add_run("Kỳ báo cáo: ")
        run_meta_period.font.bold = True
        p_meta.add_run(f"{reporting_period}\n")
        
        run_meta2 = p_meta.add_run("Tệp nguồn: ")
        run_meta2.font.bold = True
        p_meta.add_run(f"{filename} ({file_metadata.get('file_size_mb', 0):.2f} MB)\n")

        run_meta3 = p_meta.add_run("Ngày thực hiện: ")
        run_meta3.font.bold = True
        p_meta.add_run(f"{datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")

    @classmethod
    def _setup_headers_footers(cls, doc, results: Dict[str, Any]):
        """Sets up consistent header and footer with dynamic page numbering."""
        # Create a new section to separate header/footer from the cover page
        body_section = doc.sections[-1]
        body_section.header.is_linked_to_previous = False
        body_section.footer.is_linked_to_previous = False

        # Header Text
        header = body_section.header
        p_head = header.paragraphs[0]
        p_head.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_head.paragraph_format.space_after = Pt(12)
        run_head = p_head.add_run("Báo Cáo Phân Tích ExcelMind Agent AI")
        run_head.font.size = Pt(8.5)
        run_head.font.color.rgb = cls.COLOR_LIGHT_MUTED_RGB

        # Footer Text and Page Number
        footer = body_section.footer
        p_foot = footer.paragraphs[0]
        p_foot.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run_foot_text = p_foot.add_run("Trang ")
        run_foot_text.font.size = Pt(9)
        run_foot_text.font.color.rgb = cls.COLOR_LIGHT_MUTED_RGB
        
        run_page = p_foot.add_run()
        run_page.font.size = Pt(9)
        run_page.font.color.rgb = cls.COLOR_LIGHT_MUTED_RGB
        cls.add_page_number(run_page)

    @classmethod
    def _add_executive_summary(cls, doc, results: Dict[str, Any]):
        """Creates the executive summary dashboard section."""
        h1 = doc.add_paragraph()
        h1.paragraph_format.space_before = Pt(24)
        h1.paragraph_format.space_after = Pt(12)
        run_h1 = h1.add_run("I. TỔNG QUAN HỒ SƠ DỮ LIỆU (EXECUTIVE DASHBOARD)")
        run_h1.font.size = Pt(16)
        run_h1.font.bold = True
        run_h1.font.color.rgb = cls.COLOR_PRIMARY_RGB

        # Descriptive text
        p_desc = doc.add_paragraph()
        p_desc.add_run(
            "Phần này cung cấp cái nhìn tổng quan cấp cao nhất về tệp dữ liệu đã tải lên, bao gồm "
            "số lượng bảng tính (Sheets), tổng dung lượng và các thông số chất lượng cốt lõi."
        )

        # Dashboard Grid Table (1 row, 3 columns for KPIs)
        table = doc.add_table(rows=1, cols=3)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        kpi_data = [
            ("TỔNG SỐ SHEETS", str(results.get("total_sheets", 1)), cls.COLOR_PRIMARY_HEX),
            ("ĐIỂM CHẤT LƯỢNG TB", f"{cls._calculate_average_score(results)}/100", "059669"), # Green accent
            ("DỊ BIỆT DỮ LIỆU", f"{cls._count_total_outliers(results)} Phát hiện", "DC2626") # Red accent
        ]

        for i, (title, val, color) in enumerate(kpi_data):
            cell = table.cell(0, i)
            cls.set_cell_background(cell, cls.COLOR_BG_LIGHT_HEX)
            cls.set_cell_margins(cell, top=140, bottom=140, left=140, right=140)
            
            p_title = cell.paragraphs[0]
            p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run_t = p_title.add_run(title + "\n")
            run_t.font.size = Pt(9)
            run_t.font.bold = True
            run_t.font.color.rgb = cls.COLOR_SECONDARY_RGB
            
            run_v = p_title.add_run(val)
            run_v.font.size = Pt(20)
            run_v.font.bold = True
            run_v.font.color.rgb = RGBColor.from_string(color)

        doc.add_paragraph()  # Spacer

    @classmethod
    def _calculate_average_score(cls, results: Dict[str, Any]) -> int:
        """Calculates the average quality score across sheets."""
        sheets = results.get("sheets", {})
        if not sheets:
            return 100
        total_score = 0
        count = 0
        for sheet_profile in sheets.values():
            total_score += sheet_profile.get("quality_score", 100)
            count += 1
        return round(total_score / count) if count > 0 else 100

    @classmethod
    def _count_total_outliers(cls, results: Dict[str, Any]) -> int:
        """Counts the total number of outliers detected across all sheets."""
        sheets = results.get("sheets", {})
        total = 0
        for sheet_profile in sheets.values():
            anomalies = sheet_profile.get("anomalies", {})
            outliers = anomalies.get("outliers", {})
            for col_meta in outliers.values():
                total += col_meta.get("count", 0)
        return total

    @classmethod
    def _add_business_risks(cls, doc, results: Dict[str, Any]):
        """Adds business risks & recommendations section."""
        business_risks = results.get("business_risks", [])
        if not business_risks:
            return

        doc.add_page_break()

        h1 = doc.add_paragraph()
        h1.paragraph_format.space_before = Pt(24)
        h1.paragraph_format.space_after = Pt(12)
        run_h1 = h1.add_run("II. CẢNH BÁO RỦI RO NGHIỆP VỤ & KHUYẾN NGHỊ")
        run_h1.font.size = Pt(16)
        run_h1.font.bold = True
        run_h1.font.color.rgb = cls.COLOR_PRIMARY_RGB

        p_desc = doc.add_paragraph()
        p_desc.add_run(
            "Phần này cung cấp các rủi ro kinh doanh, xu hướng và cảnh báo nghiêm trọng được quét "
            "từ số liệu thực tế bằng các thuật toán nghiệp vụ Business Analyst của ExcelMind AI."
        )

        for risk in business_risks:
            table = doc.add_table(rows=1, cols=1)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            cell = table.cell(0, 0)
            
            # Soft orange bg for callouts
            cls.set_cell_background(cell, "FFFBEB")
            cls.set_cell_margins(cell, top=120, bottom=120, left=140, right=140)
            
            p = cell.paragraphs[0]
            
            run_title = p.add_run(f"🚨 Cảnh báo: {risk.get('category')} - {risk.get('target')}\n")
            run_title.font.bold = True
            run_title.font.size = Pt(11)
            run_title.font.color.rgb = RGBColor(180, 83, 9)
            
            run_detail = p.add_run(f"Mô tả: {risk.get('detail')}\n")
            run_detail.font.bold = True
            run_detail.font.size = Pt(10)
            run_detail.font.color.rgb = RGBColor(120, 53, 15)
            
            run_exp = p.add_run(f"Giải thích BA: {risk.get('explanation')}\n")
            run_exp.font.size = Pt(9.5)
            run_exp.font.color.rgb = cls.COLOR_SECONDARY_RGB
            run_exp.italic = True
            
            run_cause = p.add_run(f"Nguyên nhân giả định: {risk.get('root_cause')}\n")
            run_cause.font.size = Pt(9.5)
            run_cause.font.color.rgb = cls.COLOR_SECONDARY_RGB
            run_cause.italic = True
            
            run_rec = p.add_run(f"Khuyến nghị hành động: {risk.get('recommendation')}")
            run_rec.font.bold = True
            run_rec.font.size = Pt(9.5)
            run_rec.font.color.rgb = cls.COLOR_PRIMARY_RGB
            
            doc.add_paragraph()  # spacer

    @classmethod
    def _add_sheets_profiling(cls, doc, results: Dict[str, Any]):
        """Adds detailed profiling for each individual sheet, including metrics, stats, tables, anomalies, and charts."""
        h1 = doc.add_paragraph()
        h1.paragraph_format.space_before = Pt(24)
        h1.paragraph_format.space_after = Pt(12)
        run_h1 = h1.add_run("III. CHI TIẾT CẤU TRÚC VÀ CHẤT LƯỢNG TỪNG SHEET")
        run_h1.font.size = Pt(16)
        run_h1.font.bold = True
        run_h1.font.color.rgb = cls.COLOR_PRIMARY_RGB

        sheets = results.get("sheets", {})
        for sheet_name, profile in sheets.items():
            doc.add_paragraph()  # Spacer
            
            # Heading 2 - Sheet Name
            h2 = doc.add_paragraph()
            h2.paragraph_format.space_before = Pt(14)
            h2.paragraph_format.space_after = Pt(6)
            run_h2 = h2.add_run(f"Sheet: {sheet_name}")
            run_h2.font.size = Pt(13)
            run_h2.font.bold = True
            run_h2.font.color.rgb = cls.COLOR_SECONDARY_RGB

            # Sheet Metadata Overview
            overview = profile.get("overview", {})
            shape = overview.get("shape", {})
            
            p_desc = doc.add_paragraph()
            p_desc.add_run("Bảng phân tích thuộc tính kỹ thuật và chỉ số khuyết thiếu:\n").font.bold = True
            
            # Sheet Stats Table
            tbl_stats = doc.add_table(rows=6, cols=2)
            tbl_stats.alignment = WD_TABLE_ALIGNMENT.CENTER
            
            stats_rows = [
                ("Số dòng (Rows)", f"{shape.get('rows', 0):,} dòng"),
                ("Số cột (Columns)", f"{shape.get('cols', 0):,} cột"),
                ("Dòng trùng lặp", f"{overview.get('duplicate_rows', 0):,} dòng"),
                ("Bộ nhớ chiếm dụng", f"{overview.get('memory_usage_kb', 0):,.2f} KB"),
                ("Điểm chất lượng Sheet", f"{profile.get('quality_score', 100)} / 100"),
                ("Nhận định tổng quan", "Cấu trúc chuẩn hóa, sẳn sàng truy vấn." if profile.get('quality_score', 100) > 80 else "Có một số ô trống hoặc dòng trùng lặp cần làm sạch.")
            ]

            for idx, (label, val) in enumerate(stats_rows):
                cell_l = tbl_stats.cell(idx, 0)
                cell_v = tbl_stats.cell(idx, 1)
                
                cls.set_cell_margins(cell_l, top=70, bottom=70, left=100, right=100)
                cls.set_cell_margins(cell_v, top=70, bottom=70, left=100, right=100)
                
                cell_l.paragraphs[0].add_run(label).font.bold = True
                cell_v.paragraphs[0].add_run(val)
                
                # Stripe row backgrounds
                if idx % 2 == 1:
                    cls.set_cell_background(cell_l, cls.COLOR_BG_LIGHT_HEX)
                    cls.set_cell_background(cell_v, cls.COLOR_BG_LIGHT_HEX)

            # Generate and embed a static chart
            chart_path = cls.generate_static_chart(sheet_name, profile, settings.REPORT_DIR)
            if chart_path and os.path.exists(chart_path):
                p_chart = doc.add_paragraph()
                p_chart.paragraph_format.space_before = Pt(14)
                p_chart.paragraph_format.space_after = Pt(14)
                p_chart.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_chart.add_run().add_picture(chart_path, width=Inches(5.0))
                
                # Add chart caption
                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_after = Pt(12)
                run_cap = p_cap.add_run(f"Biểu đồ 1: Phân bố tóm tắt số liệu kỹ thuật sheet '{sheet_name}'")
                run_cap.font.size = Pt(8.5)
                run_cap.italic = True
                run_cap.font.color.rgb = cls.COLOR_SECONDARY_RGB

            # Add Outliers section for this sheet
            cls._add_sheet_anomalies(doc, profile)

    @classmethod
    def _add_sheet_anomalies(cls, doc, profile_data: Dict[str, Any]):
        """Adds a subsection highlighting outliers and their AI business explanations."""
        anomalies = profile_data.get("anomalies", {})
        outliers = anomalies.get("outliers", {})
        explanations = anomalies.get("explanations", {})

        if not outliers:
            return

        # Heading 3 - Anomalies
        h3 = doc.add_paragraph()
        h3.paragraph_format.space_before = Pt(12)
        h3.paragraph_format.space_after = Pt(6)
        run_h3 = h3.add_run("⚠️ Bản ghi dị biệt dữ liệu (Outliers detected)")
        run_h3.font.size = Pt(11.5)
        run_h3.font.bold = True
        run_h3.font.color.rgb = RGBColor(220, 38, 38) # Red alert tone

        p_intro = doc.add_paragraph()
        p_intro.add_run(
            "Thuật toán Isolation Forest và IQR phát hiện các bất thường sau trong phân phối dữ liệu cột số. "
            "Trợ lý AI BA phân tích ngữ cảnh và đề xuất giải thích:"
        )

        for col, col_meta in outliers.items():
            count = col_meta.get("count", 0)
            if count == 0:
                continue

            p_col = doc.add_paragraph()
            p_col.paragraph_format.left_indent = Inches(0.25)
            
            run_col = p_col.add_run(f"• Cột '{col}': ")
            run_col.font.bold = True
            
            p_col.add_run(f"Phát hiện {count} dòng dị biệt. ")
            samples = col_meta.get("sample_outliers", [])
            if samples:
                p_col.add_run(f"Giá trị bất thường tiêu biểu: {', '.join(map(str, samples[:4]))}.\n")

            # Add AI explanation
            explanation = explanations.get(col, "Chưa có giải thích cụ thể cho cột này.")
            p_exp = doc.add_paragraph()
            p_exp.paragraph_format.left_indent = Inches(0.5)
            
            # Format explanation as blockquote style
            run_label = p_exp.add_run("💡 AI Phân tích Nghiệp Vụ: ")
            run_label.font.bold = True
            run_label.font.color.rgb = cls.COLOR_PRIMARY_RGB
            
            run_txt = p_exp.add_run(explanation)
            run_txt.italic = True
            run_txt.font.size = Pt(10)

    @classmethod
    def _add_relationships_section(cls, doc, results: Dict[str, Any]):
        """Adds a section detailing multi-sheet connections and primary/foreign keys."""
        relationships = results.get("relationships", [])
        if not relationships:
            return

        doc.add_page_break()

        h1 = doc.add_paragraph()
        h1.paragraph_format.space_before = Pt(24)
        h1.paragraph_format.space_after = Pt(12)
        run_h1 = h1.add_run("IV. PHÂN TÍCH LIÊN KẾT ĐA SHEET (PK/FK RELATIONSHIPS)")
        run_h1.font.size = Pt(16)
        run_h1.font.bold = True
        run_h1.font.color.rgb = cls.COLOR_PRIMARY_RGB

        p_desc = doc.add_paragraph()
        p_desc.add_run(
            "Để hỗ trợ cho việc kết nối dữ liệu (Joins), so sánh chéo và báo cáo tổng hợp, "
            "hệ thống tự động phân tích độ tương đồng về kiểu dữ liệu và trùng lặp phân phối giá trị để "
            "phát hiện mối quan hệ liên kết thực thể (Primary Key / Foreign Key) giữa các sheet:"
        )

        # Create Relationships Table
        table = doc.add_table(rows=1, cols=4)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        # Header Row
        hdr_cells = table.rows[0].cells
        headers = ["Từ Bảng (Sheet/Cột FK)", "Đến Bảng (Sheet/Cột PK)", "Mức độ Trùng khớp", "Loại Liên Kết"]
        for i, header_text in enumerate(headers):
            cell = hdr_cells[i]
            cls.set_cell_background(cell, cls.COLOR_PRIMARY_HEX)
            cls.set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
            
            p = cell.paragraphs[0]
            run = p.add_run(header_text)
            run.font.bold = True
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(255, 255, 255)

        for idx, rel in enumerate(relationships):
            row_cells = table.add_row().cells
            
            from_text = f"Sheet: {rel.get('from_sheet')}\nCột: {rel.get('from_column')}"
            to_text = f"Sheet: {rel.get('to_sheet')}\nCột: {rel.get('to_column')}"
            overlap = f"{rel.get('overlap_percentage', 0)}%"
            rel_type = rel.get("relationship_type", "many_to_many")

            row_cells[0].paragraphs[0].add_run(from_text)
            row_cells[1].paragraphs[0].add_run(to_text)
            row_cells[2].paragraphs[0].add_run(overlap)
            
            # Align overlap percentage center
            row_cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            run_type = row_cells[3].paragraphs[0].add_run(rel_type)
            run_type.font.bold = True
            
            # Apply padding and alternate striping
            for i in range(4):
                cell = row_cells[i]
                cls.set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
                if idx % 2 == 1:
                    cls.set_cell_background(cell, cls.COLOR_BG_LIGHT_HEX)

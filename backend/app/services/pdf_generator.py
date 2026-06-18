"""
PDF Generator Service - Generate high-quality PDF reports using Jinja2 and WeasyPrint
from Excel data analysis profiling results.
"""

import os
import logging
import socket
from datetime import datetime
from typing import Dict, Any

from jinja2 import Environment, FileSystemLoader

# Import GTK3 path configuration from backend app settings first to ensure WeasyPrint works on Windows
from backend.app.config import settings
from backend.app.services.docx_exporter import DocxExporter

# Setup WeasyPrint HTML safely
try:
    from weasyprint import HTML, default_url_fetcher
    WEASYPRINT_AVAILABLE = True
except Exception as e:
    logger = logging.getLogger(__name__)
    logger.error(f"Failed to import WeasyPrint: {e}. PDF generation will fall back to mockup.")
    WEASYPRINT_AVAILABLE = False

logger = logging.getLogger(__name__)


def custom_url_fetcher(url, *args, **kwargs):
    """
    Block all external network requests to prevent hangs during PDF generation
    while enabling local file loading (for embedded charts).
    """
    if url.startswith("http://") or url.startswith("https://"):
        raise ValueError("Network requests are disabled for security and offline performance.")
    return default_url_fetcher(url, *args, **kwargs)


class PdfGenerator:
    """
    Service for rendering A4-sized PDF reports using dynamic HTML templates
    compiled with Jinja2 and converted via WeasyPrint.
    """

    @classmethod
    def export(cls, analysis_id: str, results: Dict[str, Any]) -> str:
        """
        Renders the Jinja2 template and writes the PDF using WeasyPrint.
        """
        # Set short socket timeout to prevent WeasyPrint from hanging on external font downloads in offline/restricted networks
        socket.setdefaulttimeout(5.0)
        
        os.makedirs(settings.REPORT_DIR, exist_ok=True)
        pdf_filename = f"analysis_report_{analysis_id}.pdf"
        pdf_filepath = os.path.join(settings.REPORT_DIR, pdf_filename)

        try:
            # 1. Setup Jinja2 Environment
            templates_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
            env = Environment(loader=FileSystemLoader(templates_dir))
            template = env.get_template("report_template.html")

            # 2. Extract and format metrics for the cover and dashboard
            file_metadata = results.get("file_metadata", {})
            filename = file_metadata.get("filename", "Dữ liệu Excel")
            file_size_mb = file_metadata.get("file_size_mb", 0.0)
            total_sheets = results.get("total_sheets", 1)

            # Generate static charts using DocxExporter's highly visual Matplotlib engine
            sheets_data = results.get("sheets", {})
            avg_quality_score = 0
            total_outliers = 0
            
            for sheet_name, profile in sheets_data.items():
                # Add/Generate static chart PNG path
                chart_path = DocxExporter.generate_static_chart(sheet_name, profile, settings.REPORT_DIR)
                if chart_path:
                    # Convert to absolute path URI or simple absolute path for WeasyPrint compatibility
                    profile["chart_path"] = chart_path
                
                avg_quality_score += profile.get("quality_score", 100)
                
                # Count outliers
                anomalies = profile.get("anomalies", {})
                outliers = anomalies.get("outliers", {})
                for col_meta in outliers.values():
                    total_outliers += col_meta.get("count", 0)

            avg_quality_score = round(avg_quality_score / len(sheets_data)) if sheets_data else 100

            # 3. Context parameters for rendering
            context = {
                "title": "ExcelMind Data Insights",
                "filename": filename,
                "file_size_mb": file_size_mb,
                "date": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "total_sheets": total_sheets,
                "avg_quality_score": avg_quality_score,
                "total_outliers": total_outliers,
                "sheets": sheets_data,
                "relationships": results.get("relationships", []),
                "business_risks": results.get("business_risks", []),
                "company_name": results.get("company_name", "Công ty Cổ phần ExcelMind"),
                "reporting_period": results.get("reporting_period", "Quý 1/2026"),
            }

            # 4. Render HTML content
            rendered_html = template.render(context)

            # 5. Convert HTML to PDF via WeasyPrint
            if WEASYPRINT_AVAILABLE:
                logger.info(f"Generating PDF with WeasyPrint: {pdf_filepath}")
                HTML(string=rendered_html).write_pdf(pdf_filepath, url_fetcher=custom_url_fetcher)
            else:
                # Fallback dry-run file creation for testing environments lacking GTK3
                logger.warning("WeasyPrint not available. Creating dry-run mockup PDF file.")
                with open(pdf_filepath, "wb") as f:
                    f.write(b"%PDF-1.4 Mockup PDF content for testing without GTK3 dependencies.")

            logger.info(f"PDF report successfully exported at: {pdf_filepath}")
            return pdf_filepath

        except Exception as e:
            logger.error(f"Failed to generate PDF report for {analysis_id}: {e}", exc_info=True)
            raise e

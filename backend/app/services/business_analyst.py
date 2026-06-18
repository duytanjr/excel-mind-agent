"""
Business Analyst Engine - Specialized engine for scanning business risk warnings
and generating executive business insights with root causes and actionable recommendations.
"""

import logging
from typing import Dict, Any, List
import pandas as pd
import numpy as np

from backend.app.config import settings

logger = logging.getLogger(__name__)


class BusinessAnalystEngine:
    """
    Scans sheets for business risk warnings and generates structured BA insights.
    """

    @classmethod
    def scan_sheet_risks(cls, df: pd.DataFrame, sheet_name: str) -> List[Dict[str, Any]]:
        """
        Scan a single sheet's dataframe for concrete business risk warnings.
        """
        warnings = []
        if df.empty:
            return warnings

        # Normalize column names for search
        normalized_cols = {str(col).strip().lower(): col for col in df.columns}

        # 1. Look for Revenue / Sales columns
        revenue_col = None
        for key in ["doanh thu", "doanh số", "revenue", "sales", "revenue_vnd", "doanh_thu"]:
            if key in normalized_cols:
                revenue_col = normalized_cols[key]
                break

        # 2. Look for Profit / Margin columns
        profit_col = None
        for key in ["lợi nhuận", "profit", "margin", "loi_nhuan", "gross_profit"]:
            if key in normalized_cols:
                profit_col = normalized_cols[key]
                break

        # 3. Look for entity identifier columns (Product, Employee, Region)
        product_col = None
        for key in ["sản phẩm", "product", "sp", "san_pham"]:
            if key in normalized_cols:
                product_col = normalized_cols[key]
                break

        employee_col = None
        for key in ["nhân viên", "employee", "staff", "salesperson", "nhan_vien"]:
            if key in normalized_cols:
                employee_col = normalized_cols[key]
                break

        region_col = None
        for key in ["khu vực", "region", "kv", "khu_vuc"]:
            if key in normalized_cols:
                region_col = normalized_cols[key]
                break

        # --- Warning 1: Consecutive Drop in Revenue (Trend Warning) ---
        if revenue_col and df.shape[0] >= 3:
            try:
                # If there's an employee or product column, check their individual trends
                if employee_col:
                    grouped = df.groupby(employee_col)[revenue_col].apply(list).to_dict()
                    for emp, revs in grouped.items():
                        if len(revs) >= 3:
                            # Check if the last 3 values are strictly decreasing
                            last_3 = revs[-3:]
                            if last_3[0] > last_3[1] > last_3[2]:
                                warnings.append({
                                    "type": "trend_warning",
                                    "category": "Nhân viên",
                                    "target": str(emp),
                                    "detail": f"Doanh thu của nhân viên '{emp}' ghi nhận sụt giảm liên tiếp trong 3 kỳ gần nhất ({last_3[0]:,.0f} -> {last_3[1]:,.0f} -> {last_3[2]:,.0f}).",
                                    "metric": f"{last_3[2] - last_3[0]:,.0f}"
                                })
                
                if product_col:
                    grouped = df.groupby(product_col)[revenue_col].apply(list).to_dict()
                    for prod, revs in grouped.items():
                        if len(revs) >= 3:
                            last_3 = revs[-3:]
                            if last_3[0] > last_3[1] > last_3[2]:
                                warnings.append({
                                    "type": "trend_warning",
                                    "category": "Sản phẩm",
                                    "target": str(prod),
                                    "detail": f"Doanh thu dòng sản phẩm '{prod}' sụt giảm liên tiếp trong 3 kỳ gần nhất ({last_3[0]:,.0f} -> {last_3[1]:,.0f} -> {last_3[2]:,.0f}).",
                                    "metric": f"{last_3[2] - last_3[0]:,.0f}"
                                })
            except Exception as e:
                logger.error(f"Error scanning trend warnings: {e}")

        # --- Warning 2: Negative Profits / Margins ---
        if profit_col:
            try:
                # Check for individual records with negative profit
                negatives = df[df[profit_col] < 0]
                if not negatives.empty:
                    # Group by product if possible to summarize
                    if product_col:
                        bad_products = negatives.groupby(product_col)[profit_col].sum().to_dict()
                        for prod, loss in bad_products.items():
                            warnings.append({
                                "type": "margin_warning",
                                "category": "Lợi nhuận âm",
                                "target": str(prod),
                                "detail": f"Dòng sản phẩm '{prod}' đang chịu mức biên lợi nhuận âm (Tổng lỗ gộp tích lũy: {loss:,.0f}).",
                                "metric": f"{loss:,.0f}"
                             })
                    else:
                        warnings.append({
                            "type": "margin_warning",
                            "category": "Lợi nhuận âm",
                            "target": "Tổng hợp giao dịch",
                            "detail": f"Phát hiện {len(negatives)} giao dịch kinh doanh có biên lợi nhuận bị thâm hụt (âm).",
                            "metric": f"{negatives[profit_col].sum():,.0f}"
                        })
            except Exception as e:
                logger.error(f"Error scanning profit warnings: {e}")

        return warnings

    @classmethod
    def generate_ba_narrative(cls, warnings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Call Groq LLM to synthesize warnings into premium Vietnamese BA narratives.
        If no API key is available, use a highly sophisticated rule-based translation template.
        """
        enriched_warnings = []
        if not warnings:
            return enriched_warnings

        # Check for LLM API keys
        has_key = settings.GROQ_API_KEY or settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY

        for warn in warnings:
            detail = warn["detail"]
            category = warn["category"]
            target = warn["target"]
            w_type = warn["type"]

            explanation = ""
            root_cause = ""
            recommendation = ""

            if has_key:
                try:
                    prompt = (
                        f"Dưới đây là một cảnh báo rủi ro phát hiện được từ dữ liệu kinh doanh:\n"
                        f"- Loại cảnh báo: {w_type} (Mục tiêu: {category} - {target})\n"
                        f"- Chi tiết số liệu: {detail}\n\n"
                        f"Hãy viết một phản hồi phân tích nghiệp vụ chuẩn BA (Business Analyst) bằng tiếng Việt chuyên nghiệp, ngắn gọn (khoảng 3 câu).\n"
                        f"Phản hồi PHẢI tuân thủ cấu trúc chính xác sau (vui lòng sử dụng đúng tiêu đề):\n"
                        f"Giải thích: [Giải thích ngắn gọn ý nghĩa của rủi ro này đối với dòng tiền hoặc vận hành doanh nghiệp]\n"
                        f"Nguyên nhân: [Đưa ra 2 nguyên nhân giả định thực tế kinh doanh có thể dẫn đến hiện tượng này]\n"
                        f"Khuyến nghị: [Đề xuất 2 hành động cụ thể doanh nghiệp cần triển khai ngay để xử lý]\n"
                    )

                    if settings.GROQ_API_KEY:
                        from langchain_groq import ChatGroq
                        llm = ChatGroq(
                            groq_api_key=settings.GROQ_API_KEY,
                            model_name=settings.LLM_MODEL_GROQ,
                            temperature=0.3
                        )
                        resp = llm.invoke(prompt)
                        content = resp.content.strip()
                    elif settings.OPENAI_API_KEY:
                        from langchain_openai import ChatOpenAI
                        llm = ChatOpenAI(
                            openai_api_key=settings.OPENAI_API_KEY,
                            model_name=settings.LLM_MODEL_OPENAI,
                            temperature=0.3
                        )
                        resp = llm.invoke(prompt)
                        content = resp.content.strip()

                    # Parse response content
                    lines = content.split("\n")
                    for line in lines:
                        if line.startswith("Giải thích:") or line.startswith("**Giải thích:**"):
                            explanation = line.replace("Giải thích:", "").replace("**Giải thích:**", "").strip()
                        elif line.startswith("Nguyên nhân:") or line.startswith("**Nguyên nhân:**"):
                            root_cause = line.replace("Nguyên nhân:", "").replace("**Nguyên nhân:**", "").strip()
                        elif line.startswith("Khuyến nghị:") or line.startswith("**Khuyến nghị:**"):
                            recommendation = line.replace("Khuyến nghị:", "").replace("**Khuyến nghị:**", "").strip()

                except Exception as e:
                    logger.error(f"Failed to generate LLM BA narrative: {e}")

            # Fallback if LLM fails or is not present
            if not explanation or not root_cause or not recommendation:
                if w_type == "trend_warning":
                    explanation = f"Chỉ số doanh số của {target} ghi nhận xu hướng sụt giảm liên tục. Điều này phản ánh sự suy giảm sức mua hoặc hiệu suất khai thác thị trường ở phân khúc này."
                    root_cause = "Có thể do yếu tố mùa vụ kinh doanh (seasonality), sự trỗi dậy của đối thủ cạnh tranh trực tiếp, hoặc thiếu hụt các chương trình xúc tiến bán hàng thu hút."
                    recommendation = "Cần tổ chức họp rà soát hoạt động kinh doanh ngay với đội bán hàng liên quan, đánh giá lại chính sách chiết khấu/khuyến mãi và kiểm tra tính ổn định nguồn cung."
                else:
                    explanation = f"Ghi nhận mức lợi nhuận âm tại mục {target}, gây ảnh hưởng tiêu cực đến tổng hòa lợi nhuận gộp của doanh nghiệp."
                    root_cause = "Có thể do áp dụng chương trình chiết khấu thương mại quá sâu, chi phí giá vốn hàng bán (COGS) tăng đột biến, hoặc lỗi nhập sai giá trị đơn giá bán."
                    recommendation = "Thực hiện rà soát cơ cấu giá vốn và giá bán hiện hành của {target}, siết chặt hạn mức chiết khấu và phê duyệt giao dịch lỗ gộp."

            enriched_warnings.append({
                "type": w_type,
                "category": category,
                "target": target,
                "detail": detail,
                "explanation": explanation,
                "root_cause": root_cause,
                "recommendation": recommendation
            })

        return enriched_warnings

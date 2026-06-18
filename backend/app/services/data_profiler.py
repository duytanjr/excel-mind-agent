"""
Data Profiler Service

Performs statistical analysis on parsed Excel data:
- Descriptive statistics (mean, median, std, min, max)
- Distribution analysis (top values, frequencies)
- Outlier detection (IQR method)
- Correlation analysis (for numeric columns)
- Data quality metrics (null %, duplicates, etc.)

Output: JSON-structured profile for LLM agents to interpret
"""

import logging
from typing import Dict, List, Any, Optional, Tuple, Union
from backend.app.services.excel_parser import ExcelParser
from pathlib import Path
import json

import pandas as pd
import numpy as np
from scipy import stats

logger = logging.getLogger(__name__)


class DataProfiler:
    """
    Generate comprehensive data profile for analysis.
    """
    
    # Constants
    IQR_MULTIPLIER = 1.5  # Standard IQR for outlier detection
    TOP_VALUES_COUNT = 10  # Top N values to report
    CORRELATION_THRESHOLD = 0.7  # Strong correlation threshold
    
    def __init__(
        self,
        df: pd.DataFrame,
        sheet_name: str = "Sheet1",
        language: str = "vi",
    ):
        """
        Initialize profiler.
        
        Args:
            df: Pandas DataFrame to profile
            sheet_name: Name of sheet being profiled
            language: Language for output ('vi', 'en')
        """
        self.df = df
        self.sheet_name = sheet_name
        self.language = language
        self.numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        self.text_cols = self.df.select_dtypes(include=['object', 'string']).columns.tolist()
    
    def profile(self) -> Dict[str, Any]:
        """
        Generate complete data profile.
        
        Returns:
            Dict with keys:
            - overview: Basic stats (shape, nulls, duplicates)
            - numeric_columns: Stats for numeric columns
            - text_columns: Stats for text columns
            - correlations: Pairwise correlations (if >= 2 numeric columns)
            - anomalies: Detected outliers and anomalies
            - quality_score: Data quality metric (0-1)
        """
        logger.info(f"Profiling data: {self.sheet_name}")
        
        profile = {
            "sheet_name": self.sheet_name,
            "language": self.language,
            "overview": self._profile_overview(),
            "numeric_columns": self._profile_numeric_columns(),
            "text_columns": self._profile_text_columns(),
            "correlations": self._profile_correlations(),
            "anomalies": self._detect_anomalies(),
            "quality_score": self._calculate_quality_score(),
            "profiled_at": pd.Timestamp.now().isoformat(),
        }
        
        logger.info("Data profiling completed")
        return profile
    
    def _profile_overview(self) -> Dict[str, Any]:
        """
        Generate overview statistics.
        
        Returns:
            Dict with shape, nulls, duplicates, memory usage
        """
        shape = self.df.shape
        total_cells = shape[0] * shape[1]
        null_cells = self.df.isnull().sum().sum()
        
        duplicate_rows = int(self.df.duplicated().sum()) if shape[0] > 0 else 0
        duplicate_percentage = round(duplicate_rows / shape[0] * 100, 2) if shape[0] > 0 else 0.0
        null_percentage = round(null_cells / total_cells * 100, 2) if total_cells > 0 else 0.0
        
        datetime_cols_count = len(self.df.select_dtypes(include=['datetime64']).columns) if shape[1] > 0 else 0
        
        return {
            "shape": {
                "rows": shape[0],
                "columns": shape[1],
                "total_cells": total_cells,
            },
            "nulls": {
                "total_null_cells": int(null_cells),
                "null_percentage": null_percentage,
            },
            "duplicates": {
                "duplicate_rows": duplicate_rows,
                "duplicate_percentage": duplicate_percentage,
            },
            "memory_usage_mb": round(self.df.memory_usage(deep=True).sum() / 1024 / 1024, 2),
            "column_types": {
                "numeric": len(self.numeric_cols),
                "text": len(self.text_cols),
                "datetime": datetime_cols_count,
                "other": max(0, len(self.df.columns) - len(self.numeric_cols) 
                        - len(self.text_cols)
                        - datetime_cols_count),
            },
        }
    
    def _profile_numeric_columns(self) -> Dict[str, Dict[str, Any]]:
        """
        Generate statistics for numeric columns.
        
        Returns:
            Dict mapping column names to statistics
        """
        stats_dict = {}
        
        for col in self.numeric_cols:
            data = self.df[col].dropna()
            
            if len(data) == 0:
                continue
            
            col_stats = {
                "dtype": str(self.df[col].dtype),
                "count": int(len(data)),
                "null_count": int(self.df[col].isnull().sum()),
                "null_percentage": round(self.df[col].isnull().sum() / len(self.df) * 100, 2),
                "descriptive": {
                    "min": float(data.min()),
                    "q1": float(data.quantile(0.25)),
                    "median": float(data.median()),
                    "q3": float(data.quantile(0.75)),
                    "max": float(data.max()),
                    "mean": float(data.mean()),
                    "std": float(data.std()),
                    "variance": float(data.var()),
                    "range": float(data.max() - data.min()),
                },
                "skewness": {
                    "value": float(data.skew()) if len(data) >= 3 else 0,
                    "interpretation": self._interpret_skewness(data.skew()) if len(data) >= 3 else "insufficient_data",
                },
                "kurtosis": {
                    "value": float(data.kurtosis()) if len(data) >= 4 else 0,
                    "interpretation": self._interpret_kurtosis(data.kurtosis()) if len(data) >= 4 else "insufficient_data",
                },
                "top_values": self._get_top_values(col),
            }
            
            stats_dict[col] = col_stats
        
        return stats_dict
    
    def _profile_text_columns(self) -> Dict[str, Dict[str, Any]]:
        """
        Generate statistics for text columns.
        
        Returns:
            Dict mapping column names to text statistics
        """
        stats_dict = {}
        
        for col in self.text_cols:
            data = self.df[col].dropna()
            
            if len(data) == 0:
                continue
            
            col_stats = {
                "dtype": str(self.df[col].dtype),
                "count": int(len(data)),
                "null_count": int(self.df[col].isnull().sum()),
                "null_percentage": round(self.df[col].isnull().sum() / len(self.df) * 100, 2),
                "unique_count": int(data.nunique()),
                "unique_percentage": round(data.nunique() / len(data) * 100, 2),
                "top_values": self._get_top_values(col, top_n=10),
                "value_lengths": {
                    "min": int(data.str.len().min()),
                    "max": int(data.str.len().max()),
                    "mean": round(data.str.len().mean(), 2),
                },
            }
            
            stats_dict[col] = col_stats
        
        return stats_dict
    
    def _profile_correlations(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Compute pairwise correlations between numeric columns.
        
        Returns:
            Dict with strong correlations (above threshold)
        """
        if len(self.numeric_cols) < 2:
            return {"correlations": []}
        
        # Compute correlation matrix
        corr_matrix = self.df[self.numeric_cols].corr()
        
        # Extract strong correlations
        correlations = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i + 1, len(corr_matrix.columns)):
                corr_value = corr_matrix.iloc[i, j]
                
                if abs(corr_value) >= self.CORRELATION_THRESHOLD:
                    correlations.append({
                        "column1": corr_matrix.columns[i],
                        "column2": corr_matrix.columns[j],
                        "correlation": round(float(corr_value), 3),
                        "strength": self._interpret_correlation(corr_value),
                    })
        
        # Sort by absolute correlation value
        correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        
        return {
            "correlations": correlations,
            "threshold": self.CORRELATION_THRESHOLD,
        }
    

    def _detect_anomalies(self) -> Dict[str, Any]:
        """
        Detect outliers and anomalies using multiple methods (IQR, z-score, modified z-score, Isolation Forest).

        Returns:
            Dict with detected outliers per numeric column, methods used, and AI explanations.
        """
        anomalies = {
            "outliers": {},
            "explanations": {},
            "empty_columns": [],
        }

        for col in self.numeric_cols:
            data = self.df[col].dropna()

            if len(data) == 0:
                anomalies["empty_columns"].append(col)
                continue

            # IQR method
            Q1 = data.quantile(0.25)
            Q3 = data.quantile(0.75)
            IQR = Q3 - Q1
            lower_iqr = Q1 - self.IQR_MULTIPLIER * IQR
            upper_iqr = Q3 + self.IQR_MULTIPLIER * IQR
            iqr_mask = (data < lower_iqr) | (data > upper_iqr)

            # Z-score method (standard)
            z_outliers = []
            if len(data) >= 3:
                try:
                    z_scores = np.abs(stats.zscore(data))
                    z_mask = z_scores > 3.0
                    z_outliers = data[z_mask]
                except Exception:
                    z_outliers = []

            # Modified z-score (robust, uses median absolute deviation)
            mod_z_outliers = []
            if len(data) >= 3:
                median = np.median(data)
                mad = np.median(np.abs(data - median))
                if mad == 0:
                    mod_z_mask = np.zeros(len(data), dtype=bool)
                else:
                    modified_z_scores = 0.6745 * (data - median) / mad
                    mod_z_mask = np.abs(modified_z_scores) > 3.5
                mod_z_outliers = data[mod_z_mask]

            # Isolation Forest method
            iforest_outliers = []
            if len(data) >= 10:
                try:
                    from sklearn.ensemble import IsolationForest
                    X = data.values.reshape(-1, 1)
                    clf = IsolationForest(random_state=42, contamination='auto')
                    preds = clf.fit_predict(X)
                    iforest_outliers = data[preds == -1]
                except Exception:
                    iforest_outliers = []

            # Combine unique outlier values
            combined_outlier_vals = pd.concat([
                data[iqr_mask],
                pd.Series(z_outliers),
                pd.Series(mod_z_outliers),
                pd.Series(iforest_outliers)
            ]).dropna().drop_duplicates()

            outlier_indices = self.df.index[self.df[col].isin(combined_outlier_vals)].tolist()

            if len(outlier_indices) > 0:
                anomalies["outliers"][col] = {
                    "count": len(outlier_indices),
                    "percentage": round(len(outlier_indices) / len(data) * 100, 2),
                    "bounds": {
                        "iqr_lower": round(float(lower_iqr), 2),
                        "iqr_upper": round(float(upper_iqr), 2),
                    },
                    "methods": {
                        "iqr_multiplier": self.IQR_MULTIPLIER,
                        "zscore_threshold": 3.0,
                        "modified_zscore_threshold": 3.5,
                        "isolation_forest": "auto",
                    },
                    "sample_outliers": [float(val) for val in combined_outlier_vals.head(5).tolist()],
                }
                
                # Generate explanation
                anomalies["explanations"][col] = self._explain_outliers(col, data, combined_outlier_vals, outlier_indices)

        return anomalies

    def _explain_outliers(self, col: str, data: pd.Series, outliers: pd.Series, indices: List[Any]) -> str:
        """
        Generates business-friendly explanations in Vietnamese for detected outliers.
        Uses LLM if available; otherwise, falls back to a highly robust rule-based description.
        """
        mean_val = float(data.mean())
        median_val = float(data.median())
        max_val = float(outliers.max()) if len(outliers) > 0 else float(data.max())
        min_val = float(outliers.min()) if len(outliers) > 0 else float(data.min())
        count_outliers = len(outliers)
        
        # Check if LLM API keys are configured and try to call LLM
        from backend.app.config import settings
        
        has_key = settings.GROQ_API_KEY or settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY
        
        if has_key:
            try:
                # Build context for LLM
                prompt = (
                    f"Dưới đây là thông tin về các điểm dị biệt (outliers) phát hiện được trong cột '{col}' của bảng dữ liệu:\n"
                    f"- Tổng số dòng: {len(data)}\n"
                    f"- Số điểm dị biệt: {count_outliers} ({count_outliers/len(data)*100:.1f}%)\n"
                    f"- Giá trị trung bình: {mean_val:.2f}\n"
                    f"- Trung vị: {median_val:.2f}\n"
                    f"- Giá trị dị biệt lớn nhất: {max_val:.2f}\n"
                    f"- Giá trị dị biệt nhỏ nhất: {min_val:.2f}\n"
                    f"- Một số mẫu giá trị dị biệt: {[float(x) for x in outliers.head(5).tolist()]}\n\n"
                    f"Hãy viết một đoạn giải thích ngắn gọn bằng tiếng Việt (khoảng 3-5 câu) đứng dưới góc độ của một chuyên gia phân tích kinh doanh (Business Analyst).\n"
                    f"Nội dung cần có:\n"
                    f"1. Nhận xét mức độ chênh lệch của các giá trị dị biệt so với trung bình.\n"
                    f"2. Đưa ra các giả định kinh doanh thực tế có thể dẫn đến sự bất thường này (ví dụ: giao dịch đặc biệt, lỗi nhập liệu, seasonality, chiết khấu sâu, ...).\n"
                    f"3. Khuyến nghị hành động tiếp theo cho doanh nghiệp để xác thực số liệu này (vui lòng sử dụng rõ từ khóa 'Khuyến nghị' trong câu đề xuất)."
                )
                
                # Try Groq first as it is preferred and fast
                if settings.GROQ_API_KEY:
                    from langchain_groq import ChatGroq
                    llm = ChatGroq(
                        groq_api_key=settings.GROQ_API_KEY,
                        model_name=settings.LLM_MODEL_GROQ,
                        temperature=0.3
                    )
                    resp = llm.invoke(prompt)
                    return resp.content.strip()
                elif settings.OPENAI_API_KEY:
                    from langchain_openai import ChatOpenAI
                    llm = ChatOpenAI(
                        openai_api_key=settings.OPENAI_API_KEY,
                        model_name=settings.LLM_MODEL_OPENAI,
                        temperature=0.3
                    )
                    resp = llm.invoke(prompt)
                    return resp.content.strip()
            except Exception as e:
                # Log error and fall back to rule-based explainer
                pass

        # Robust Rule-Based Fallback Explainer
        explanation_parts = []
        
        # High value outliers comparison
        if max_val > mean_val * 2:
            ratio = max_val / mean_val if mean_val != 0 else 1
            explanation_parts.append(
                f"Phát hiện các điểm dữ liệu lớn bất thường trong cột '{col}'. Giá trị lớn nhất ({max_val:,.1f}) "
                f"gấp khoảng {ratio:.1f} lần giá trị trung bình ({mean_val:,.1f}) của cột."
            )
            explanation_parts.append(
                "Trong thực tế kinh doanh, điều này có thể phản ánh các giao dịch có quy mô đặc biệt lớn, doanh số đột biến "
                "do mùa vụ cao điểm, sự kiện khuyến mại lớn hoặc hợp đồng bán buôn đặc biệt."
            )
        elif min_val < mean_val * 0.2 and min_val > 0:
            explanation_parts.append(
                f"Phát hiện một số giá trị trong cột '{col}' thấp hơn đáng kể so với mức bình thường. "
                f"Giá trị dị biệt thấp nhất ghi nhận là {min_val:,.1f} so với trung vị là {median_val:,.1f}."
            )
            explanation_parts.append(
                "Sự sụt giảm này có thể phản ánh chính sách chiết khấu sâu kịch sàn, lỗi kỹ thuật giảm giá "
                "hoặc việc điều chỉnh trả hàng từ khách hàng."
            )
        else:
            explanation_parts.append(
                f"Cột '{col}' chứa {count_outliers} điểm dị biệt nằm ngoài phân phối chuẩn của dữ liệu thông thường."
            )
            explanation_parts.append(
                "Sự lệch chuẩn này có thể do hành vi dữ liệu mang tính phân mảnh hoặc do cấu trúc phân phối không đồng đều."
            )

        # Common business warning & next steps
        explanation_parts.append(
            f"Lưu ý: Không loại trừ khả năng xảy ra sai sót hoặc nhầm lẫn trong quá trình nhập liệu số liệu tại các dòng chỉ số này."
        )
        explanation_parts.append(
            f"Khuyến nghị: Cần đối chiếu chéo số liệu tại các hàng dị biệt có chỉ số (index) đầu tiên: {indices[:3]} "
            f"với hóa đơn chứng từ gốc hoặc trao đổi với bộ phận kế toán để làm rõ tính hợp lệ trước khi đưa vào báo cáo tổng kết."
        )
        
        return " ".join(explanation_parts)
    
    def _calculate_quality_score(self) -> float:
        """
        Calculate overall data quality score (0-1).
        
        Factors:
        - Data completeness (null percentage)
        - Uniqueness (duplicates)
        - Consistency (value distributions)
        
        Returns:
            Quality score between 0 and 1
        """
        if self.df.shape[0] == 0 or self.df.shape[1] == 0:
            return 1.0  # Default perfect score for empty/structure-only data
            
        # Start with perfect score
        score = 1.0
        
        # Penalize for null values
        total_cells = self.df.shape[0] * self.df.shape[1]
        null_percentage = self.df.isnull().sum().sum() / total_cells * 100
        score -= min(null_percentage / 100, 0.3)  # Max 30% penalty
        
        # Penalize for duplicates
        duplicate_percentage = self.df.duplicated().sum() / len(self.df) * 100
        score -= min(duplicate_percentage / 100, 0.2)  # Max 20% penalty
        
        # Ensure score is between 0 and 1
        score = max(0, min(score, 1.0))
        
        return round(score, 2)
    
    def _get_top_values(
        self,
        col: str,
        top_n: int = None,
    ) -> List[Dict[str, Any]]:
        """
        Get top N most frequent values in a column.
        
        Args:
            col: Column name
            top_n: Number of top values (default: TOP_VALUES_COUNT)
            
        Returns:
            List of dicts with value and count
        """
        if top_n is None:
            top_n = self.TOP_VALUES_COUNT
        
        value_counts = self.df[col].value_counts(dropna=True).head(top_n)
        
        result = [
            {
                "value": str(val) if val is not None else "NULL",
                "count": int(count),
                "percentage": round(count / len(self.df) * 100, 2) if len(self.df) > 0 else 0.0,
            }
            for val, count in value_counts.items()
        ]
        
        return result
    
    @staticmethod
    def _interpret_skewness(skew_value: float) -> str:
        """Interpret skewness value."""
        abs_skew = abs(skew_value)
        if abs_skew < 0.5:
            return "approximately_symmetric"
        elif abs_skew < 1:
            return "moderately_skewed"
        else:
            direction = "right_skewed" if skew_value > 0 else "left_skewed"
            return f"highly_{direction}"
    
    @staticmethod
    def _interpret_kurtosis(kurt_value: float) -> str:
        """Interpret kurtosis value."""
        if kurt_value < 0:
            return "platykurtic_flat"
        elif kurt_value > 0:
            return "leptokurtic_peaked"
        else:
            return "mesokurtic_normal"
    
    @staticmethod
    def _interpret_correlation(corr_value: float) -> str:
        """Interpret correlation strength."""
        abs_corr = abs(corr_value)
        if abs_corr >= 0.9:
            return "very_strong"
        elif abs_corr >= 0.7:
            return "strong"
        elif abs_corr >= 0.5:
            return "moderate"
        else:
            return "weak"


def profile_dataframe(
    df: pd.DataFrame,
    sheet_name: str = "Sheet1",
    language: str = "vi",
) -> Dict[str, Any]:
    """
    Convenience function to profile a DataFrame.
    
    Args:
        df: Pandas DataFrame
        sheet_name: Name of the sheet/dataset
        language: Output language
        
    Returns:
        Data profile dictionary
    """
    profiler = DataProfiler(df, sheet_name=sheet_name, language=language)
    return profiler.profile()


def profile_excel_file(
    file_path: str,
    sheet_name: Union[str, int] = 0,
    language: str = "vi",
) -> Dict[str, Any]:
    """
    Profile Excel file directly.
    
    Args:
        file_path: Path to Excel file
        sheet_name: Sheet to profile
        language: Output language
        
    Returns:
        Data profile dictionary
    """
    df = ExcelParser.read_sheet_as_dataframe(file_path, sheet_name=sheet_name)
    return profile_dataframe(df, sheet_name=str(sheet_name), language=language)


class WorkbookProfiler:
    """
    Profiles an entire workbook, including multi-sheet analysis and relationship detection.
    """
    def __init__(self, sheets: Dict[str, pd.DataFrame], language: str = "vi"):
        self.sheets = sheets
        self.language = language

    def detect_relationships(self) -> List[Dict[str, Any]]:
        relationships = []
        sheet_names = list(self.sheets.keys())
        
        for i in range(len(sheet_names)):
            for j in range(i + 1, len(sheet_names)):
                s1, s2 = sheet_names[i], sheet_names[j]
                df1, df2 = self.sheets[s1], self.sheets[s2]
                
                # Check column pairs
                for col1 in df1.columns:
                    for col2 in df2.columns:
                        # Clean column names to check similarity
                        c1_clean = str(col1).lower().replace("_", "").replace(" ", "")
                        c2_clean = str(col2).lower().replace("_", "").replace(" ", "")
                        
                        # Direct name match or highly similar name
                        if c1_clean == c2_clean or (len(c1_clean) > 3 and c1_clean in c2_clean) or (len(c2_clean) > 3 and c2_clean in c1_clean):
                            # Try calculating overlap
                            try:
                                vals1 = set(df1[col1].dropna().unique())
                                vals2 = set(df2[col2].dropna().unique())
                                
                                if not vals1 or not vals2:
                                    continue
                                    
                                intersection = vals1.intersection(vals2)
                                if not intersection:
                                    continue
                                    
                                cov1 = len(intersection) / len(vals1)
                                cov2 = len(intersection) / len(vals2)
                                
                                # If significant overlap, record potential relation
                                if cov1 >= 0.1 or cov2 >= 0.1:
                                    # Determine cardinality
                                    is_s1_unique = df1[col1].is_unique if len(df1) > 0 else False
                                    is_s2_unique = df2[col2].is_unique if len(df2) > 0 else False
                                    
                                    rel_type = "many_to_many"
                                    pk_sheet, pk_column = None, None
                                    fk_sheet, fk_column = None, None
                                    
                                    if is_s1_unique and not is_s2_unique:
                                        rel_type = "one_to_many"
                                        pk_sheet, pk_column = s1, col1
                                        fk_sheet, fk_column = s2, col2
                                    elif is_s2_unique and not is_s1_unique:
                                        rel_type = "one_to_many"
                                        pk_sheet, pk_column = s2, col2
                                        fk_sheet, fk_column = s1, col1
                                    elif is_s1_unique and is_s2_unique:
                                        rel_type = "one_to_one"
                                        pk_sheet, pk_column = s1, col1
                                        fk_sheet, fk_column = s2, col2
                                        
                                    relationships.append({
                                        "sheet1": s1,
                                        "column1": col1,
                                        "sheet2": s2,
                                        "column2": col2,
                                        "overlap_count": len(intersection),
                                        "coverage_sheet1": round(cov1, 2),
                                        "coverage_sheet2": round(cov2, 2),
                                        "relationship_type": rel_type,
                                        "pk_candidate": {"sheet": pk_sheet, "column": pk_column} if pk_sheet else None,
                                        "fk_candidate": {"sheet": fk_sheet, "column": fk_column} if fk_sheet else None,
                                    })
                            except Exception:
                                continue
        return relationships

    def profile(self) -> Dict[str, Any]:
        """
        Generate complete multi-sheet profile.
        """
        return {
            "relationships": self.detect_relationships(),
            "total_sheets": len(self.sheets),
            "sheet_names": list(self.sheets.keys()),
        }

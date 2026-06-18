import os
import json
import pandas as pd
from backend.app.services.data_profiler import DataProfiler, profile_excel_file


def test_dataprofiler_sample_sales():
    path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    assert os.path.exists(path), f"Test data not found: {path}"

    # Load "Sales" sheet using pandas
    df = pd.read_excel(path, sheet_name="Sales")
    
    # Initialize profiler
    profiler = DataProfiler(df, sheet_name="Sales", language="vi")
    profile = profiler.profile()
    
    # 1. Structure validation
    assert profile["sheet_name"] == "Sales"
    assert profile["language"] == "vi"
    assert "overview" in profile
    assert "numeric_columns" in profile
    assert "text_columns" in profile
    assert "correlations" in profile
    assert "anomalies" in profile
    assert "quality_score" in profile
    assert "profiled_at" in profile

    # 2. Overview validation
    overview = profile["overview"]
    assert overview["shape"]["rows"] == 100
    assert overview["shape"]["columns"] == 7
    assert "nulls" in overview
    assert "duplicates" in overview
    assert "column_types" in overview

    # 3. Numeric columns validation
    numeric = profile["numeric_columns"]
    assert "Revenue" in numeric
    revenue_stats = numeric["Revenue"]
    assert revenue_stats["dtype"].startswith("float") or revenue_stats["dtype"].startswith("int")
    assert "descriptive" in revenue_stats
    assert "mean" in revenue_stats["descriptive"]
    assert "median" in revenue_stats["descriptive"]
    assert "skewness" in revenue_stats
    assert "kurtosis" in revenue_stats

    # 4. Text columns validation
    text = profile["text_columns"]
    assert "Product" in text
    product_stats = text["Product"]
    assert product_stats["unique_count"] == 4  # Laptop, Mouse, Keyboard, Monitor
    assert "top_values" in product_stats
    assert len(product_stats["top_values"]) > 0

    # 5. Correlations validation
    correlations = profile["correlations"]
    assert "correlations" in correlations
    # Quantity and Price shouldn't have extremely high correlation, 
    # but let's check structure
    assert isinstance(correlations["correlations"], list)

    # 6. Anomalies validation
    anomalies = profile["anomalies"]
    assert "outliers" in anomalies
    assert "empty_columns" in anomalies

    # 7. Quality score validation
    assert 0.0 <= profile["quality_score"] <= 1.0

    # 8. JSON serializability check (CRITICAL!)
    try:
        json_str = json.dumps(profile, ensure_ascii=False)
        assert len(json_str) > 0
    except TypeError as e:
        assert False, f"Profile output is not JSON serializable: {e}"


def test_profile_excel_file_helper():
    path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    profile = profile_excel_file(path, sheet_name="Sales", language="vi")
    assert profile["sheet_name"] == "Sales"
    assert profile["overview"]["shape"]["rows"] == 100


def test_dataprofiler_completely_empty_dataframe():
    """
    Test that DataProfiler can handle a completely empty DataFrame (0 rows, 0 columns)
    without raising ZeroDivisionError or deprecation warnings.
    """
    df = pd.DataFrame()
    profiler = DataProfiler(df, sheet_name="EmptySheet")
    profile = profiler.profile()
    
    assert profile["sheet_name"] == "EmptySheet"
    assert profile["overview"]["shape"]["rows"] == 0
    assert profile["overview"]["shape"]["columns"] == 0
    assert profile["overview"]["nulls"]["null_percentage"] == 0.0
    assert profile["overview"]["duplicates"]["duplicate_percentage"] == 0.0
    assert profile["quality_score"] == 1.0


def test_dataprofiler_structural_empty_dataframe():
    """
    Test that DataProfiler can handle a structural empty DataFrame (some columns, 0 rows)
    without raising ZeroDivisionError.
    """
    df = pd.DataFrame(columns=["Sales", "Target", "Region"])
    # Convert types so select_dtypes behaves predictably
    df["Sales"] = df["Sales"].astype(float)
    df["Target"] = df["Target"].astype(float)
    df["Region"] = df["Region"].astype(str)
    
    profiler = DataProfiler(df, sheet_name="StructEmptySheet")
    profile = profiler.profile()
    
    assert profile["sheet_name"] == "StructEmptySheet"
    assert profile["overview"]["shape"]["rows"] == 0
    assert profile["overview"]["shape"]["columns"] == 3
    assert profile["overview"]["nulls"]["null_percentage"] == 0.0
    assert profile["overview"]["duplicates"]["duplicate_percentage"] == 0.0
    assert profile["quality_score"] == 1.0


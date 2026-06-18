import pytest
import pandas as pd
import numpy as np
from backend.app.services.data_profiler import DataProfiler, WorkbookProfiler


def test_workbook_profiler_relationship_detection():
    # 1. Create sample mock dataframes
    # Sheet 1: Products (Unique ProductID - Primary Key candidate)
    products_df = pd.DataFrame({
        "ProductID": ["P001", "P002", "P003", "P004"],
        "ProductName": ["Laptop", "Monitor", "Keyboard", "Mouse"],
        "UnitPrice": [1200.0, 300.0, 50.0, 25.0]
    })
    
    # Sheet 2: Sales (Duplicate ProductID - Foreign Key candidate)
    sales_df = pd.DataFrame({
        "OrderID": [101, 102, 103, 104, 105],
        "ProductID": ["P001", "P002", "P001", "P003", "P999"], # P999 is non-overlapping
        "Quantity": [1, 2, 1, 5, 2],
        "Revenue": [1200.0, 600.0, 1200.0, 250.0, 80.0]
    })
    
    sheets = {
        "Products": products_df,
        "Sales": sales_df
    }
    
    # 2. Instantiate WorkbookProfiler
    profiler = WorkbookProfiler(sheets)
    profile_results = profiler.profile()
    
    # 3. Assertions
    assert profile_results["total_sheets"] == 2
    assert "relationships" in profile_results
    
    relationships = profile_results["relationships"]
    assert len(relationships) > 0
    
    # Verify the specific relationship on ProductID
    rel = relationships[0]
    assert rel["column1"] == "ProductID"
    assert rel["column2"] == "ProductID"
    
    # Verify PK/FK candidate identification
    # Since Products has unique ProductID and Sales has duplicates:
    assert rel["relationship_type"] == "one_to_many"
    assert rel["pk_candidate"]["sheet"] == "Products"
    assert rel["fk_candidate"]["sheet"] == "Sales"
    
    # Verify overlap coverage
    assert rel["overlap_count"] == 3  # P001, P002, P003 overlap
    assert rel["coverage_sheet1"] == 0.75  # 3 out of 4 in Products
    assert rel["coverage_sheet2"] == 0.75  # 3 out of 4 unique in Sales (P001, P002, P003 exist, P999 doesn't)


def test_data_profiler_outlier_explanation_and_isolation_forest():
    # 1. Create dataset with a massive outlier in Revenue
    data = {
        "OrderID": list(range(1, 15)),
        "Revenue": [100.0, 110.0, 105.0, 95.0, 120.0, 100.0, 105.0, 90.0, 115.0, 100.0, 105.0, 95.0, 110.0, 7500.0] # 7500.0 is outlier
    }
    df = pd.DataFrame(data)
    
    # 2. Profile Sales sheet
    profiler = DataProfiler(df, sheet_name="Sales", language="vi")
    profile_data = profiler.profile()
    
    # 3. Assertions
    assert "anomalies" in profile_data
    anomalies = profile_data["anomalies"]
    
    assert "outliers" in anomalies
    assert "Revenue" in anomalies["outliers"]
    
    outliers_meta = anomalies["outliers"]["Revenue"]
    assert outliers_meta["count"] >= 1
    assert 7500.0 in outliers_meta["sample_outliers"]
    
    # Check that methods include Isolation Forest
    assert "isolation_forest" in outliers_meta["methods"]
    
    # Verify AI/fallback Vietnamese explanation
    assert "explanations" in anomalies
    assert "Revenue" in anomalies["explanations"]
    explanation = anomalies["explanations"]["Revenue"]
    
    # Validate explanation features Vietnamese keywords
    assert "dị biệt" in explanation or "bất thường" in explanation
    assert "Revenue" in explanation
    assert "Khuyến nghị" in explanation or "đề xuất" in explanation.lower() or "khuyên" in explanation.lower()

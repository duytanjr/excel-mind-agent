import os
from backend.app.services.excel_parser import parse_excel_file, ExcelParser


def test_parse_sample_sales_file():
    path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    assert os.path.exists(path), f"Test data not found: {path}"

    result = parse_excel_file(path)

    # Basic structure
    assert "total_sheets" in result
    assert result["total_sheets"] >= 1
    assert "sheets" in result
    assert isinstance(result["sheets"], list)

    # Expect Sales and Employees sheets
    sheet_names = [s["name"] for s in result["sheets"]]
    assert "Sales" in sheet_names
    assert "Employees" in sheet_names

    # Check Sales sheet metadata
    sales_sheet = next(s for s in result["sheets"] if s["name"] == "Sales")
    assert sales_sheet["shape"]["rows"] == 100
    assert "Revenue" in sales_sheet["columns"]
    assert len(sales_sheet["sample_rows"]) > 0
    assert sales_sheet["header_row"] == 0


def test_excelparser_class_direct():
    path = os.path.join("backend", "tests", "data", "sample_sales.xlsx")
    parser = ExcelParser(path)
    parsed = parser.parse()
    assert parsed["file_name"].endswith("sample_sales.xlsx")
    assert parsed["total_sheets"] == 2


def test_parse_merged_cells():
    import tempfile
    import openpyxl
    
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp_path = tmp.name
        
    try:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "MergedSheet"
        
        # Column headers
        ws["A1"] = "Category"
        ws["B1"] = "Item"
        
        # Row data with merged cell A2:A3
        ws["A2"] = "Electronics"
        ws["B2"] = "Laptop"
        ws["B3"] = "Phone"
        ws.merge_cells("A2:A3")
        
        wb.save(tmp_path)
        wb.close()
        
        # Parse using parser
        parser = ExcelParser(tmp_path)
        assert parser.has_merged_cells is True
        
        result = parser.parse()
        sheet = result["sheets"][0]
        samples = sheet["sample_rows"]
        
        # Check that both rows have "Electronics" in "Category" column
        assert samples[0]["Category"] == "Electronics"
        assert samples[0]["Item"] == "Laptop"
        
        # Without unmerging, samples[1]["Category"] would be None/NaN
        assert samples[1]["Category"] == "Electronics"
        assert samples[1]["Item"] == "Phone"
        
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


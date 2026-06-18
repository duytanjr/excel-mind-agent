"""Generate sample Excel files for testing"""

import pandas as pd
import numpy as np
from pathlib import Path

# Create test directory if not exists
test_data_dir = Path("backend/tests/data")
test_data_dir.mkdir(parents=True, exist_ok=True)

# Sample 1: Sales Data
np.random.seed(42)
dates = pd.date_range('2024-01-01', periods=100)
sales_data = {
    'Date': dates,
    'Product': np.random.choice(['Laptop', 'Mouse', 'Keyboard', 'Monitor'], 100),
    'Quantity': np.random.randint(1, 50, 100),
    'Price': np.random.uniform(50, 2000, 100),
    'Region': np.random.choice(['North', 'South', 'East', 'West'], 100),
    'Salesperson': np.random.choice(['Alice', 'Bob', 'Charlie', 'Diana'], 100),
}

# Add some nulls
sales_data['Region'][5:8] = None
sales_data['Salesperson'][20] = None

df_sales = pd.DataFrame(sales_data)
df_sales['Revenue'] = df_sales['Quantity'] * df_sales['Price']

# Write to Excel
file_path = test_data_dir / "sample_sales.xlsx"
with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
    df_sales.to_excel(writer, sheet_name='Sales', index=False)
    
    # Add second sheet
    employees = {
        'Employee': ['Alice', 'Bob', 'Charlie', 'Diana'],
        'Department': ['Sales', 'Sales', 'Sales', 'Marketing'],
        'Salary': [50000, 60000, 55000, 52000],
    }
    pd.DataFrame(employees).to_excel(writer, sheet_name='Employees', index=False)

print(f"✓ Created test file: {file_path}")
print(f"  - Sheet 1 (Sales): {len(df_sales)} rows x {len(df_sales.columns)} columns")
print(f"  - Sheet 2 (Employees): 4 rows x 3 columns")

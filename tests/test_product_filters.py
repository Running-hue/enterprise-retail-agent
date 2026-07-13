import pandas as pd

from app.tools.product_filters import PRODUCT_FILTER_DESCRIPTION, filter_product_lines
from app.tools.analysis_tools import analyze_product_performance


def test_filter_product_lines_excludes_business_non_products():
    frame = pd.DataFrame({
        "stock_code": ["A1", "POST", "M", "D", "C2", "B2"],
        "description": ["Widget", "Postage", "Manual", "Discount", "Carriage", "Bank charges"],
    })
    filtered = filter_product_lines(frame)
    assert filtered["stock_code"].tolist() == ["A1"]


def test_product_analysis_exposes_central_filter_description(retail_db):
    result = analyze_product_performance(database_path=retail_db)
    assert result.status == "success"
    assert result.evidence[0].filters["non_product_filter"] == PRODUCT_FILTER_DESCRIPTION


def test_product_filter_changes_result_when_non_merchandise_dominates(retail_db):
    import sqlite3
    with sqlite3.connect(retail_db) as connection:
        connection.execute("INSERT INTO transactions (invoice_no, stock_code, description, quantity, invoice_date, unit_price, customer_id, country, is_return, line_revenue) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", ("FEE1", "POST", "POSTAGE", 1, "2023-12-20", 9999, "101", "United Kingdom", 0, 9999))
    filtered = analyze_product_performance(top_n=1, exclude_non_merchandise=True, database_path=retail_db)
    unfiltered = analyze_product_performance(top_n=1, exclude_non_merchandise=False, database_path=retail_db)
    assert filtered.data[0]["stock_code"] != "POST"
    assert unfiltered.data[0]["stock_code"] == "POST"
    assert filtered.evidence[0].supporting_data[0]["excluded_rows"] == 1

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


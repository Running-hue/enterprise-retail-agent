from pathlib import Path
import sqlite3

from app.tools.analysis_tools import (
    analyze_country_performance, analyze_product_performance, analyze_return_rate,
    analyze_sales_trend, detect_sales_anomalies, perform_rfm_segmentation,
)


def test_four_core_analysis_tools_produce_evidence(retail_db):
    results = [
        analyze_country_performance(database_path=retail_db),
        analyze_product_performance(database_path=retail_db),
        analyze_return_rate(database_path=retail_db),
        perform_rfm_segmentation(database_path=retail_db),
    ]
    assert all(result.status == "success" and result.evidence for result in results)


def test_sales_trend_creates_chart(retail_db, monkeypatch, tmp_path):
    monkeypatch.setattr("app.tools.analysis_tools.CHART_DIR", tmp_path)
    result = analyze_sales_trend(database_path=retail_db)
    assert result.status == "success"
    assert result.chart_paths and Path(result.chart_paths[0]).exists()


def test_empty_analysis_is_incomplete(tmp_path):
    database = tmp_path / "empty.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE transactions (country TEXT, invoice_no TEXT, customer_id TEXT, line_revenue REAL, is_return INTEGER)")
    assert analyze_country_performance(database_path=database).status == "incomplete"


def test_rfm_contains_required_segment_field(retail_db):
    result = perform_rfm_segmentation(database_path=retail_db)
    assert result.data and all("segment" in row for row in result.data)


def test_rfm_has_independent_evidence_for_every_segment_and_total(retail_db):
    result = perform_rfm_segmentation(database_path=retail_db)
    metrics = {item.metric: item for item in result.evidence}
    expected = {f"rfm_segment_count.{name}" for name in ("high_value", "loyal", "potential", "at_risk", "low_value")}
    assert expected <= set(metrics)
    assert "rfm_total_customers" in metrics
    for metric in expected:
        item = metrics[metric]
        assert isinstance(item.value, int)
        assert item.unit == "customers"
        assert item.supporting_data[0]["segment"] == item.filters["segment"]
        assert "customer_count" in item.supporting_data[0]
        assert "total_customers" in item.supporting_data[0]
        assert "date_range" in item.supporting_data[0]
        assert "method" in item.supporting_data[0]


def test_rfm_answer_counts_are_validated(retail_db):
    from app.validation.evidence import validate_execution_result

    result = validate_execution_result(perform_rfm_segmentation(database_path=retail_db))
    assert result.status == "success"


def test_rfm_empty_data_is_incomplete(tmp_path):
    database = tmp_path / "empty_rfm.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE transactions (customer_id TEXT, invoice_no TEXT, invoice_date TEXT, line_revenue REAL, is_return INTEGER)")
    assert perform_rfm_segmentation(database_path=database).status == "incomplete"


def test_anomaly_detection_returns_evidence(retail_db):
    result = detect_sales_anomalies(database_path=retail_db)
    assert result.status == "success" and result.evidence[0].metric == "anomaly_count"

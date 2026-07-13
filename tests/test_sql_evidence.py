from app.agents.sql_agent import run_sql_agent
from app.validation.evidence import validate_execution_result
import re


def _assert_top_country_evidence(result):
    assert result.status == "success" and len(result.data) == 4
    assert len(result.evidence) == len(result.data)
    assert all(item.metric == "sql_metric.revenue" and item.unit == "currency" for item in result.evidence)
    assert all("country" in item.filters for item in result.evidence)
    assert re.search(r"(?m)^\s*[1-5]\.", result.answer) is None
    assert validate_execution_result(result).status == "success"


def test_chinese_country_top_has_evidence_per_amount(retail_db):
    _assert_top_country_evidence(run_sql_agent("销售额最高的五个国家是什么？", retail_db, agent_mode="rules"))


def test_english_country_top_has_evidence_per_amount(retail_db):
    _assert_top_country_evidence(run_sql_agent("What are the top five countries by revenue?", retail_db, agent_mode="rules"))


def test_single_total_revenue_keeps_structured_evidence(retail_db):
    result = run_sql_agent("总销售额是多少？", retail_db, agent_mode="rules")
    assert result.status == "success" and len(result.evidence) == 1
    assert result.evidence[0].metric == "sql_metric.total_revenue"
    assert validate_execution_result(result).status == "success"


def test_product_top_reuses_generic_row_evidence(retail_db):
    result = run_sql_agent("What are the top products?", retail_db, agent_mode="rules")
    assert result.status == "success" and len(result.evidence) == len(result.data)
    assert all("stock_code" in item.filters and "description" in item.filters for item in result.evidence)

import pytest

from app.agents.supervisor import route_query


@pytest.mark.parametrize(("query", "route", "analysis"), [
    ("销售额最高的五个国家是什么？", "sql_query", ""),
    ("How many orders are there?", "sql_query", ""),
    ("分析英国最近六个月的销售趋势", "statistical_analysis", "sales_trend"),
    ("哪些商品退货率最高？", "statistical_analysis", "return_rate"),
    ("对客户进行 RFM 分群", "statistical_analysis", "rfm"),
    ("找出销售异常日期", "statistical_analysis", "anomaly_detection"),
    ("分析产品表现", "statistical_analysis", "product_performance"),
    ("分析英国市场", "statistical_analysis", "country_performance"),
    ("分析英国市场并生成报告", "report_workflow", "country_performance"),
    ("Generate a Word report for sales trends", "report_workflow", "sales_trend"),
    ("今天天气如何", "unsupported", ""),
    ("", "unsupported", ""),
])
def test_supervisor_routes(query, route, analysis):
    decision = route_query(query)
    assert decision.route == route
    assert decision.analysis_type == analysis


def test_force_report_is_bounded_route():
    assert route_query("分析销售趋势", force_report=True).route == "report_workflow"

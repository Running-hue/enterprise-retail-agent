from typing import Literal

from pydantic import BaseModel, Field


Route = Literal["sql_query", "statistical_analysis", "report_workflow", "unsupported"]


class SupervisorDecision(BaseModel):
    route: Route
    task_plan: list[str] = Field(default_factory=list)
    analysis_type: str = ""
    report_required: bool = False
    missing_information: list[str] = Field(default_factory=list)


def route_query(query: str, force_report: bool = False) -> SupervisorDecision:
    """Deterministically route supported retail questions; LLM cannot invent routes."""
    text = query.strip().lower()
    report = force_report or any(token in text for token in ("报告", "report", "word"))
    if not text:
        return SupervisorDecision(route="unsupported", missing_information=["user_query"])
    if any(token in text for token in ("天气", "weather", "股票", "stock price", "写代码")):
        return SupervisorDecision(route="unsupported", missing_information=["supported retail analytics question"])

    analysis = ""
    if any(token in text for token in ("rfm", "分群", "客户细分")): analysis = "rfm"
    elif any(token in text for token in ("异常", "anomal")): analysis = "anomaly_detection"
    elif any(token in text for token in ("趋势", "trend", "最近六个月")): analysis = "sales_trend"
    elif any(token in text for token in ("退货率", "return rate")): analysis = "return_rate"
    elif any(token in text for token in ("商品", "产品", "product")): analysis = "product_performance"
    elif any(token in text for token in ("市场", "country performance")): analysis = "country_performance"

    if report:
        return SupervisorDecision(route="report_workflow", analysis_type=analysis or "country_performance", report_required=True, task_plan=["Run approved retail analysis", "Validate structured evidence", "Generate Word report"])
    if analysis:
        return SupervisorDecision(route="statistical_analysis", analysis_type=analysis, task_plan=[f"Run allow-listed {analysis} analysis", "Validate evidence", "Finalize answer"])
    if any(token in text for token in ("销售额最高", "top", "多少", "how many", "国家")):
        return SupervisorDecision(route="sql_query", task_plan=["Inspect approved schema", "Generate read-only SQL", "Execute with row limit", "Validate evidence"])
    return SupervisorDecision(route="unsupported", missing_information=["a supported sales, customer, product, return, trend, anomaly, or report request"])

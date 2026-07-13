from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agents.llm_runtime import AgentConfigurationError, invoke_structured
from app.graph.state import EnterpriseState


Route = Literal["sql_query", "statistical_analysis", "report_workflow", "unsupported"]
AnalysisType = Literal[
    "sales_trend", "country_performance", "product_performance",
    "return_rate", "rfm", "anomaly_detection",
]


class SupervisorDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Route
    task_plan: list[str] = Field(default_factory=list, max_length=6)
    analysis_type: AnalysisType | Literal[""] | None = ""
    analysis_params: dict[str, Any] = Field(default_factory=dict)
    report_required: bool = False
    missing_information: list[str] = Field(default_factory=list)
    reasoning_summary: str = ""


def route_query_rules(query: str, force_report: bool = False) -> SupervisorDecision:
    """Deterministic offline/debug routing."""
    text = query.strip().lower()
    report = force_report or any(token in text for token in ("报告", "report", "word"))
    if not text:
        return SupervisorDecision(route="unsupported", missing_information=["user_query"], reasoning_summary="empty query")
    if any(token in text for token in ("天气", "weather", "股票", "stock price", "写代码", "删除", "delete", "drop table")):
        return SupervisorDecision(route="unsupported", missing_information=["supported retail analytics question"], reasoning_summary="unsafe or unrelated request")
    analysis: AnalysisType | Literal[""] = ""
    if any(token in text for token in ("rfm", "分群", "客户细分")): analysis = "rfm"
    elif any(token in text for token in ("异常", "anomal")): analysis = "anomaly_detection"
    elif any(token in text for token in ("趋势", "trend", "最近六个月")): analysis = "sales_trend"
    elif any(token in text for token in ("退货率", "return rate")): analysis = "return_rate"
    elif any(token in text for token in ("商品", "产品", "product")): analysis = "product_performance"
    elif any(token in text for token in ("市场", "country performance")): analysis = "country_performance"
    if report:
        return SupervisorDecision(route="report_workflow", analysis_type=analysis or "country_performance", report_required=True, task_plan=["Run approved retail analysis", "Validate structured evidence", "Generate Word report"], reasoning_summary="report requested")
    if analysis:
        return SupervisorDecision(route="statistical_analysis", analysis_type=analysis, task_plan=[f"Run allow-listed {analysis} analysis", "Validate evidence", "Finalize answer"], reasoning_summary="matched analysis intent")
    if any(token in text for token in ("销售额", "revenue", "top", "多少", "how many", "how much", "国家", "订单", "客户数")):
        return SupervisorDecision(route="sql_query", task_plan=["Inspect approved schema", "Generate read-only SQL", "Execute with row limit", "Validate evidence"], reasoning_summary="matched query intent")
    return SupervisorDecision(route="unsupported", missing_information=["a supported retail analytics question"], reasoning_summary="no supported intent")


def route_query(query: str, force_report: bool = False, agent_mode: str = "rules", telemetry: EnterpriseState | None = None) -> SupervisorDecision:
    if agent_mode == "rules":
        return route_query_rules(query, force_report)
    state = telemetry if telemetry is not None else {}
    prompt = f"""You are a retail analytics router. Return only the required structured object.
Allowed routes: sql_query, statistical_analysis, report_workflow, unsupported.
Allowed analysis types: sales_trend, country_performance, product_performance, return_rate, rfm, anomaly_detection, or null.
Routing policy: direct rankings, top-N lists, totals, counts, and simple aggregations (including top countries by revenue) MUST use sql_query with analysis_type null. Use statistical_analysis only for trend, RFM, return-rate, anomaly, or multi-metric performance analysis. A report request uses report_workflow.
Never provide business results, SQL, local paths, or arbitrary node names. Reject unsafe database writes and unrelated requests.
User query: {query}
Force report: {force_report}
Create a short bounded task plan and a concise reasoning_summary."""
    last_error: Exception | None = None
    for _attempt in range(2):
        try:
            decision = invoke_structured(state, "supervisor", SupervisorDecision, prompt)
            if force_report and decision.route != "unsupported":
                decision.route = "report_workflow"
                decision.report_required = True
                decision.analysis_type = decision.analysis_type or "country_performance"
            if decision.route in {"sql_query", "unsupported"}:
                decision.analysis_type = ""
                decision.analysis_params = {}
            elif not decision.analysis_type:
                raise ValueError("analysis route requires an allow-listed analysis_type")
            return decision
        except Exception as exc:
            if isinstance(exc, AgentConfigurationError):
                raise
            last_error = exc
    raise RuntimeError(f"Qwen supervisor structured routing failed: {type(last_error).__name__}") from last_error

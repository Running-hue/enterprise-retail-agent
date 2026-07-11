from typing import Any, TypedDict


class EnterpriseState(TypedDict, total=False):
    messages: list[str]
    user_query: str
    route: str
    task_plan: list[str]
    current_step: str
    sql_query: str
    sql_result: dict[str, Any]
    analysis_type: str
    analysis_params: dict[str, Any]
    analysis_result: dict[str, Any]
    evidence: list[dict[str, Any]]
    execution_status: str
    answer: str
    chart_paths: list[str]
    report_required: bool
    report_path: str
    retry_count: int
    error: str
    trace: list[dict[str, Any]]
    result: dict[str, Any]
    database_path: str

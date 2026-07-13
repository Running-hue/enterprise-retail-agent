from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.config import CHART_DIR, REPORT_DIR
from app.tools.database_tools import execute_readonly_sql, list_tables
from app.api.serializers import sanitize_text, to_json_safe


METADATA_SQL = """SELECT
MIN(invoice_date) AS date_start,
MAX(invoice_date) AS date_end,
COUNT(*) AS transaction_count,
COUNT(DISTINCT country) AS country_count,
COUNT(DISTINCT CASE WHEN customer_id <> 'guest' THEN customer_id END) AS customer_count,
COUNT(DISTINCT stock_code) AS product_count
FROM transactions"""


def database_is_ready(database_path: Path) -> bool:
    try:
        return database_path.is_file() and "transactions" in list_tables(database_path)
    except Exception:
        return False


def load_metadata(database_path: Path) -> dict[str, Any]:
    if not database_is_ready(database_path):
        raise RuntimeError("零售数据库不可用。")
    response = execute_readonly_sql(METADATA_SQL, row_limit=1, database_path=database_path)
    if not response["ok"] or not response["rows"]:
        raise RuntimeError("无法读取零售数据元信息。")
    return to_json_safe({"dataset_name": "UCI Online Retail", **response["rows"][0], "database_ready": True})


def public_file_url(path_value: str, allowed_dir: Path, endpoint: str) -> str | None:
    if not path_value:
        return None
    try:
        path = Path(path_value).resolve()
        root = allowed_dir.resolve()
        if not path.is_relative_to(root):
            return None
        return f"/api/v1/{endpoint}/{quote(path.name)}"
    except (OSError, ValueError):
        return None


def state_to_response(state: dict[str, Any]) -> dict[str, Any]:
    route = state.get("route")
    status = state.get("execution_status", "failed")
    if route == "unsupported":
        status = "unsupported"
    sql_data = state.get("sql_result", {}).get("rows")
    analysis_data = state.get("analysis_result", {}).get("data")
    if sql_data is not None:
        result_data = sql_data
    elif analysis_data is not None:
        result_data = analysis_data
    else:
        result_data = []
    errors = state.get("result", {}).get("errors") or ([state.get("error")] if state.get("error") else [])
    chart_urls = [
        url for value in state.get("chart_paths", [])
        if (url := public_file_url(value, CHART_DIR, "charts"))
    ]
    report_url = None
    if status == "success":
        report_url = public_file_url(state.get("report_path", ""), REPORT_DIR, "reports")
    return to_json_safe({
        "status": status,
        "answer": state.get("answer") or None,
        "route": route,
        "task_plan": state.get("task_plan", []),
        "sql": state.get("sql_query", ""),
        "result_data": result_data,
        "evidence": state.get("evidence", []),
        "chart_urls": chart_urls,
        "report_url": report_url,
        "errors": [sanitize_text(str(item)) for item in errors if item],
        "execution_trace": state.get("trace", []),
        "request_id": state.get("request_id", ""),
        "agent_mode": state.get("agent_mode", "qwen"),
        "model_name": state.get("model_name", ""),
        "llm_used": state.get("llm_used", False),
        "llm_call_count": state.get("llm_call_count", 0),
        "llm_nodes": state.get("llm_nodes", []),
        "llm_errors": state.get("llm_errors", []),
        "total_duration_ms": state.get("total_duration_ms", 0),
        "node_timings": state.get("node_timings", []),
        "sql_retry_count": state.get("sql_retry_count", 0),
        "finalizer_retry_count": state.get("finalizer_retry_count", 0),
    })


def resolve_download(filename: str, allowed_dir: Path, suffixes: set[str]) -> Path:
    if not filename or Path(filename).is_absolute() or "/" in filename or "\\" in filename or filename in {".", ".."}:
        raise ValueError("非法文件名。")
    candidate = (allowed_dir / filename).resolve()
    root = allowed_dir.resolve()
    if not candidate.is_relative_to(root) or candidate.suffix.lower() not in suffixes:
        raise ValueError("不允许访问该文件类型或路径。")
    return candidate

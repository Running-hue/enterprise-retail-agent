from pathlib import Path
from typing import Any

from app.config import DATABASE_PATH
from app.tools.analysis_tools import ANALYSIS_TOOLS
from app.validation.evidence import ExecutionResult


def infer_params(query: str, analysis_type: str) -> dict[str, Any]:
    text = query.lower()
    if analysis_type == "sales_trend":
        return {"country": "United Kingdom" if "英国" in text or "united kingdom" in text else None, "frequency": "month", "months": 6 if "六个月" in text or "6 month" in text else None}
    if analysis_type == "return_rate":
        return {"group_by": "product" if "商品" in text or "product" in text else "country"}
    return {}


def run_analysis_agent(user_query: str, analysis_type: str, database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Invoke exactly one allow-listed analysis tool with structured parameters."""
    tool = ANALYSIS_TOOLS.get(analysis_type)
    if tool is None:
        return ExecutionResult(status="failed", errors=[f"Unsupported analysis tool: {analysis_type}"])
    params = infer_params(user_query, analysis_type)
    return tool(database_path=database_path, **params)

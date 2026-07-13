from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents.llm_runtime import invoke_structured
from app.config import DATABASE_PATH
from app.graph.state import EnterpriseState
from app.tools.analysis_tools import ANALYSIS_TOOLS
from app.validation.evidence import ExecutionResult


ToolName = Literal["sales_trend", "country_performance", "product_performance", "return_rate", "rfm", "anomaly_detection"]


class ToolSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: ToolName
    parameters: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class SalesTrendParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    country: str | None = None
    frequency: Literal["day", "week", "month"] = "month"
    months: int | None = Field(default=None, ge=1, le=60)


class TopNParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    top_n: int = Field(default=10, ge=1, le=50)


class ProductParams(TopNParams):
    exclude_non_merchandise: bool = True


class ReturnRateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    group_by: Literal["country", "product", "month"] = "country"


class AnomalyParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["iqr", "robust_z"] = "iqr"


PARAM_MODELS: dict[str, type[BaseModel] | None] = {
    "sales_trend": SalesTrendParams,
    "country_performance": TopNParams,
    "product_performance": ProductParams,
    "return_rate": ReturnRateParams,
    "rfm": None,
    "anomaly_detection": AnomalyParams,
}


def infer_params(query: str, analysis_type: str) -> dict[str, Any]:
    text = query.lower()
    if analysis_type == "sales_trend":
        return {"country": "United Kingdom" if "英国" in text or "united kingdom" in text else None, "frequency": "month", "months": 6 if "六个月" in text or "6 month" in text else None}
    if analysis_type == "return_rate":
        return {"group_by": "product" if "商品" in text or "product" in text else "country"}
    return {}


def _validated_params(tool_name: str, parameters: dict[str, Any]) -> dict[str, Any]:
    model = PARAM_MODELS[tool_name]
    if model is None:
        if parameters:
            raise ValueError("This tool accepts no parameters")
        return {}
    return model.model_validate(parameters).model_dump(exclude_none=True)


def run_analysis_agent(
    user_query: str,
    analysis_type: str,
    database_path: Path = DATABASE_PATH,
    agent_mode: str = "rules",
    suggested_params: dict[str, Any] | None = None,
    telemetry: EnterpriseState | None = None,
) -> ExecutionResult:
    state = telemetry if telemetry is not None else {}
    if agent_mode == "rules":
        tool_name = analysis_type
        parameters = infer_params(user_query, tool_name)
    else:
        prompt = f"""Select exactly one allow-listed retail analysis tool and valid parameters.
Allowed tools and parameter shapes:
sales_trend(country|null, frequency day|week|month, months 1..60|null);
country_performance(top_n 1..50); product_performance(top_n 1..50, exclude_non_merchandise bool);
return_rate(group_by country|product|month); rfm(no parameters); anomaly_detection(method iqr|robust_z).
Never request arbitrary Python, code execution, SQL, local paths, or tools outside this list.
User query: {user_query}
Supervisor suggestion: {analysis_type}; suggested parameters: {suggested_params or {}}"""
        try:
            selection = invoke_structured(state, "analysis_agent", ToolSelection, prompt)
            tool_name, parameters = selection.tool_name, selection.parameters
        except Exception as exc:
            return ExecutionResult(status="failed", errors=[f"Qwen tool selection failed: {type(exc).__name__}"])
    tool = ANALYSIS_TOOLS.get(tool_name)
    if tool is None:
        return ExecutionResult(status="failed", errors=[f"Unsupported analysis tool: {tool_name}"])
    try:
        params = _validated_params(tool_name, parameters)
    except (ValidationError, KeyError, ValueError) as exc:
        return ExecutionResult(status="failed", errors=[f"Invalid tool parameters: {type(exc).__name__}"])
    state["analysis_type"] = tool_name
    state["analysis_params"] = params
    return tool(database_path=database_path, **params)

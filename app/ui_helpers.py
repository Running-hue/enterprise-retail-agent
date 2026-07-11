"""Pure presentation helpers shared by Streamlit and offline tests."""

from __future__ import annotations

from typing import Any

from app.validation.numeric import format_numeric_value


STATUS_LABELS = {
    "success": "✅ 分析完成",
    "incomplete": "⚠️ 分析未完成：证据或信息不足",
    "failed": "❌ 分析失败",
    "unsupported": "ℹ️ 暂不支持该分析请求",
    "running": "⏳ 正在分析",
}

NODE_LABELS = {
    "supervisor": "任务规划",
    "sql_agent": "数据查询",
    "analysis_agent": "业务分析",
    "evidence_validator": "证据校验",
    "report_agent": "报告生成",
    "finalize": "分析完成",
}


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, f"⚠️ 未知状态：{status}")


def node_label(node: str) -> str:
    return NODE_LABELS.get(node, node or "尚未开始")


def evidence_summary(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    fields = ("metric", "value", "unit", "source_tool", "source_table", "filters")
    return [{field: item.get(field, "") for field in fields} for item in evidence]


def analysis_context(state: dict[str, Any]) -> dict[str, Any]:
    evidence = state.get("evidence") or state.get("result", {}).get("evidence") or []
    tools = sorted({item.get("source_tool", "") for item in evidence if item.get("source_tool")})
    tables = sorted({item.get("source_table", "") for item in evidence if item.get("source_table")})
    filters = [item.get("filters", {}) for item in evidence if item.get("filters")]
    parameters = state.get("analysis_params", {})
    if not parameters and filters:
        parameters = filters[0]
    return {
        "tools": tools,
        "tables": tables,
        "parameters": parameters,
        "filters": filters,
    }


def kpi_items(evidence: list[dict[str, Any]], limit: int = 6) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for item in evidence[:limit]:
        items.append({
            "label": str(item.get("metric", "核心指标")),
            "value": format_numeric_value(item.get("value", ""), item.get("unit", ""), item.get("metric", "")),
            "unit": str(item.get("unit", "")),
        })
    return items


def is_product_result(state: dict[str, Any]) -> bool:
    if state.get("analysis_type") == "product_performance":
        return True
    evidence = state.get("evidence", [])
    return any(item.get("source_tool") == "analyze_product_performance" for item in evidence)

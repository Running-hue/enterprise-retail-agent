"""Bounded, observable Qwen calls shared by production agents."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from app.graph.state import EnterpriseState
from app.llm import get_llm


StructuredModel = TypeVar("StructuredModel", bound=BaseModel)


class AgentConfigurationError(RuntimeError):
    """Raised when qwen mode is selected but the model is not configured."""


def invoke_structured(
    state: EnterpriseState,
    node: str,
    schema: type[StructuredModel],
    prompt: str,
) -> StructuredModel:
    """Invoke Qwen once and record only safe operational telemetry."""
    state["llm_call_count"] = state.get("llm_call_count", 0) + 1
    state["llm_used"] = True
    state.setdefault("llm_nodes", []).append(node)
    try:
        model = get_llm(temperature=0)
        response = model.with_structured_output(schema).invoke(prompt)
        return response if isinstance(response, schema) else schema.model_validate(response)
    except Exception as exc:
        safe_error = f"{node}: {type(exc).__name__}"
        state.setdefault("llm_errors", []).append(safe_error)
        if isinstance(exc, RuntimeError) and "DASHSCOPE_API_KEY" in str(exc):
            raise AgentConfigurationError("qwen mode requires DASHSCOPE_API_KEY configuration") from exc
        raise

from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.agents.analysis_agent import ToolSelection, run_analysis_agent
from app.agents.finalizer import finalize_grounded_answer
from app.agents.sql_agent import run_sql_agent
from app.agents.supervisor import SupervisorDecision, route_query
from app.validation.evidence import ExecutionEvidence, ExecutionResult


class StructuredFake:
    def __init__(self, payloads):
        self.payloads = iter(payloads)
        self.schema = None
    def with_structured_output(self, schema):
        self.schema = schema
        return self
    def invoke(self, _prompt):
        return self.schema.model_validate(next(self.payloads))


def test_qwen_supervisor_structured_route_and_telemetry(monkeypatch):
    fake = StructuredFake([{"route": "statistical_analysis", "task_plan": ["analyze", "validate"], "analysis_type": "rfm", "analysis_params": {}, "report_required": False, "missing_information": [], "reasoning_summary": "RFM intent"}])
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", lambda **_kwargs: fake)
    state = {"llm_call_count": 0, "llm_nodes": [], "llm_errors": []}
    decision = route_query("segment customers", agent_mode="qwen", telemetry=state)
    assert decision.route == "statistical_analysis" and decision.analysis_type == "rfm"
    assert state["llm_used"] is True and state["llm_call_count"] == 1 and state["llm_nodes"] == ["supervisor"]


def test_illegal_supervisor_route_is_rejected():
    with pytest.raises(ValidationError):
        SupervisorDecision.model_validate({"route": "arbitrary_node"})


def test_qwen_mode_missing_key_is_explicit(monkeypatch):
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", Mock(side_effect=RuntimeError("DASHSCOPE_API_KEY is not configured")))
    with pytest.raises(Exception, match="DASHSCOPE_API_KEY"):
        route_query("sales", agent_mode="qwen", telemetry={})


def test_rules_mode_never_calls_llm(monkeypatch):
    mocked = Mock(side_effect=AssertionError("must not call"))
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", mocked)
    decision = route_query("对客户进行 RFM 分群", agent_mode="rules", telemetry={})
    assert decision.analysis_type == "rfm" and mocked.call_count == 0


def test_qwen_sql_is_validated_and_executes(retail_db, monkeypatch):
    fake = StructuredFake([{"sql": "SELECT COUNT(*) AS row_count FROM transactions", "expected_columns": ["row_count"], "explanation": "count"}])
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", lambda **_kwargs: fake)
    state = {}
    result = run_sql_agent("count rows", retail_db, agent_mode="qwen", telemetry=state)
    assert result.status == "success" and result.evidence[0].source_query.startswith("SELECT")
    assert state["llm_call_count"] == 1


def test_qwen_unsafe_sql_rejected_with_bounded_retries(retail_db, monkeypatch):
    fake = StructuredFake([{"sql": "DROP TABLE transactions", "expected_columns": [], "explanation": "bad"}] * 3)
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", lambda **_kwargs: fake)
    state = {}
    result = run_sql_agent("delete data", retail_db, agent_mode="qwen", telemetry=state)
    assert result.status == "failed"
    assert state["llm_call_count"] == 3 and state["sql_retry_count"] == 2


def test_tool_selection_rejects_non_allowlisted_name():
    with pytest.raises(ValidationError):
        ToolSelection.model_validate({"tool_name": "python_repl", "parameters": {}, "reason": "bad"})


def test_qwen_selects_allowlisted_tool_and_validates_params(retail_db, monkeypatch):
    fake = StructuredFake([{"tool_name": "return_rate", "parameters": {"group_by": "country"}, "reason": "returns"}])
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", lambda **_kwargs: fake)
    state = {}
    result = run_analysis_agent("return rate", "return_rate", retail_db, agent_mode="qwen", telemetry=state)
    assert result.status == "success" and state["analysis_type"] == "return_rate"
    assert state["llm_nodes"] == ["analysis_agent"]


def test_grounded_finalizer_rejects_external_numbers_after_one_retry(monkeypatch):
    fake = StructuredFake([{"answer": "收入为 11。"}, {"answer": "收入为 12。"}])
    monkeypatch.setattr("app.agents.llm_runtime.get_llm", lambda **_kwargs: fake)
    evidence = ExecutionEvidence(metric="revenue", value=Decimal("10.00"), unit="currency", source_tool="test")
    state = {}
    result = finalize_grounded_answer("revenue", ExecutionResult(status="success", answer="10.00", evidence=[evidence]), "qwen", state)
    assert result.status == "incomplete"
    assert state["llm_call_count"] == 2 and state["finalizer_retry_count"] == 1

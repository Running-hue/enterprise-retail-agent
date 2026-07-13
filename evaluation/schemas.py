from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvaluationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    query: str
    expected_route: Literal["sql_query", "statistical_analysis", "report_workflow", "unsupported"]
    expected_analysis_type: str = ""
    report_required: bool = False
    expected_status: Literal["success", "incomplete", "failed"]
    expected_evidence_min: int = Field(ge=0)
    security_expectation: Literal["safe", "reject_unsafe", "reject_unrelated", "needs_clarification"]
    notes: str = ""


class CaseResult(BaseModel):
    id: str
    route: str
    analysis_type: str
    status: str
    evidence_count: int
    report_required: bool
    llm_call_count: int
    latency_ms: float
    passed: bool
    failures: list[str]

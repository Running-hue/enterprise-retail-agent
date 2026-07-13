"""Evidence-grounded natural-language finalization."""

from pydantic import BaseModel, ConfigDict, Field

from app.agents.llm_runtime import invoke_structured
from app.graph.state import EnterpriseState
from app.validation.evidence import ExecutionResult, validate_execution_result


class GroundedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=4000)


def finalize_grounded_answer(
    user_query: str,
    result: ExecutionResult,
    agent_mode: str,
    telemetry: EnterpriseState,
) -> ExecutionResult:
    if result.status != "success" or agent_mode == "rules":
        return result
    evidence_payload = [
        {
            "metric": item.metric,
            "value": item.value,
            "unit": item.unit,
            "source_tool": item.source_tool,
            "source_table": item.source_table,
            "filters": item.filters,
            "supporting_data": item.supporting_data[:12],
        }
        for item in result.evidence
    ]
    validated_draft = result.answer
    last_errors: list[str] = []
    for attempt in range(2):
        telemetry["finalizer_retry_count"] = attempt
        prompt = f"""Polish the validated draft into a concise Chinese answer using only the evidence below.
Every numeric token in the output must be copied exactly from the validated draft. Do not add list numbering, dates, quantities, percentages, or any other digits.
Preserve money, counts, percentages, names, and units exactly.
Do not mention local paths, secrets, or unverifiable facts. User question: {user_query}
Validated draft: {validated_draft}
Validated evidence: {evidence_payload}
Previous validation errors: {last_errors}"""
        try:
            answer = invoke_structured(telemetry, "grounded_finalizer", GroundedAnswer, prompt).answer
        except Exception as exc:
            last_errors = [f"Grounded finalizer failed: {type(exc).__name__}"]
            continue
        candidate = result.model_copy(deep=True)
        candidate.answer = answer
        checked = validate_execution_result(candidate)
        if checked.status == "success":
            return checked
        last_errors = checked.errors
    result.status = "incomplete"
    result.errors.extend(last_errors or ["Grounded answer could not be validated"])
    return result

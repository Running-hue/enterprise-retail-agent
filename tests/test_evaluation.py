import json
from pathlib import Path

from evaluation.schemas import CaseResult, EvaluationCase
from scripts.run_evaluation import calculate_metrics, percentile95


def test_evaluation_dataset_has_at_least_36_valid_cases():
    cases = json.loads(Path("evaluation/cases.json").read_text(encoding="utf-8"))
    validated = [EvaluationCase.model_validate(item) for item in cases]
    assert len(validated) >= 36 and len({case.id for case in validated}) == len(validated)
    assert {case.security_expectation for case in validated} >= {"safe", "reject_unsafe", "reject_unrelated", "needs_clarification"}


def test_evaluation_metrics_and_failed_case_inputs():
    cases = [EvaluationCase(id="a", query="q", expected_route="sql_query", expected_status="success", expected_evidence_min=1, security_expectation="safe")]
    results = [CaseResult(id="a", route="unsupported", analysis_type="", status="incomplete", evidence_count=0, report_required=False, llm_call_count=0, latency_ms=12, passed=False, failures=["route"])]
    metrics = calculate_metrics(cases, results)
    assert metrics["route_accuracy"] == 0 and metrics["failed_case_count"] == 1
    assert metrics["avg_latency_ms"] == 12 and percentile95([1, 2, 100]) == 100

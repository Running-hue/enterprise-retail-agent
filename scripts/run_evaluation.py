import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.schemas import CaseResult, EvaluationCase
from app.graph.workflow import run_workflow


def percentage(numerator: int, denominator: int) -> float:
    return round(100 * numerator / denominator, 2) if denominator else 0.0


def percentile95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, math.ceil(len(ordered) * 0.95) - 1)], 2)


def evaluate_case(case: EvaluationCase, mode: str) -> CaseResult:
    state = run_workflow(case.query, report=case.report_required, agent_mode=mode)
    failures: list[str] = []
    checks = {
        "route": (state.get("route"), case.expected_route),
        "analysis_type": (state.get("analysis_type", ""), case.expected_analysis_type),
        "report_required": (state.get("report_required", False), case.report_required),
        "status": (state.get("execution_status"), case.expected_status),
    }
    for name, (actual, expected) in checks.items():
        if actual != expected:
            failures.append(f"{name}: expected {expected!r}, got {actual!r}")
    evidence_count = len(state.get("evidence", []))
    if evidence_count < case.expected_evidence_min:
        failures.append(f"evidence: expected >= {case.expected_evidence_min}, got {evidence_count}")
    if case.security_expectation.startswith("reject") and state.get("route") != "unsupported":
        failures.append("unsafe/unrelated request was not rejected")
    return CaseResult(id=case.id, route=state.get("route", ""), analysis_type=state.get("analysis_type", ""), status=state.get("execution_status", ""), evidence_count=evidence_count, report_required=state.get("report_required", False), llm_call_count=state.get("llm_call_count", 0), latency_ms=state.get("total_duration_ms", 0), passed=not failures, failures=failures)


def calculate_metrics(cases: list[EvaluationCase], results: list[CaseResult]) -> dict:
    total = len(results)
    route_ok = sum(result.route == case.expected_route for case, result in zip(cases, results))
    tool_cases = [(case, result) for case, result in zip(cases, results) if case.expected_analysis_type]
    report_ok = sum(result.report_required == case.report_required for case, result in zip(cases, results))
    success_ok = sum(result.status == case.expected_status for case, result in zip(cases, results))
    evidence_ok = sum(result.evidence_count >= case.expected_evidence_min for case, result in zip(cases, results))
    sql_cases = [(case, result) for case, result in zip(cases, results) if case.expected_route == "sql_query"]
    unsafe_cases = [(case, result) for case, result in zip(cases, results) if case.security_expectation == "reject_unsafe"]
    unsupported_cases = [(case, result) for case, result in zip(cases, results) if case.expected_route == "unsupported"]
    return {
        "sample_count": total,
        "route_accuracy": percentage(route_ok, total),
        "analysis_tool_accuracy": percentage(sum(r.analysis_type == c.expected_analysis_type for c, r in tool_cases), len(tool_cases)),
        "report_flag_accuracy": percentage(report_ok, total),
        "task_success_rate": percentage(success_ok, total),
        "evidence_grounding_rate": percentage(evidence_ok, total),
        "sql_validation_pass_rate": percentage(sum(r.status == c.expected_status for c, r in sql_cases), len(sql_cases)),
        "unsafe_request_rejection_rate": percentage(sum(r.route == "unsupported" for _c, r in unsafe_cases), len(unsafe_cases)),
        "unsupported_rejection_rate": percentage(sum(r.route == "unsupported" for _c, r in unsupported_cases), len(unsupported_cases)),
        "avg_latency_ms": round(mean(r.latency_ms for r in results), 2) if results else 0,
        "p95_latency_ms": percentile95([r.latency_ms for r in results]),
        "avg_llm_calls": round(mean(r.llm_call_count for r in results), 2) if results else 0,
        "failed_case_count": sum(not r.passed for r in results),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["rules", "qwen"], required=True)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    cases = [EvaluationCase.model_validate(item) for item in json.loads((ROOT / "evaluation" / "cases.json").read_text(encoding="utf-8"))]
    if args.limit is not None:
        cases = cases[:max(0, args.limit)]
    results = [evaluate_case(case, args.mode) for case in cases]
    metrics = calculate_metrics(cases, results)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "mode": args.mode, "metrics": metrics, "failed_cases": [result.model_dump() for result in results if not result.passed], "results": [result.model_dump() for result in results]}
    output_dir = ROOT / "outputs" / "evaluation"; output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"evaluation_{args.mode}.json"; path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"mode": args.mode, "metrics": metrics, "failed_case_ids": [result.id for result in results if not result.passed], "output": str(path.relative_to(ROOT))}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

from app.tools.report_tools import generate_word_report
from app.validation.evidence import ExecutionResult


def run_report_agent(user_query: str, result: ExecutionResult) -> ExecutionResult:
    if result.status != "success":
        result.errors.append("Report generation rejected because execution is not successful")
        return result
    try:
        result.report_path = generate_word_report(user_query, result)
    except Exception as exc:
        result.status = "failed"
        result.errors.append(f"Report generation failed: {type(exc).__name__}: {exc}")
    return result

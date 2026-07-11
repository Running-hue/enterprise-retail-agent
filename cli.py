import argparse
import json

from app.graph.workflow import run_workflow


def main() -> None:
    parser = argparse.ArgumentParser(description="Enterprise retail analytics agent")
    parser.add_argument("query")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    state = run_workflow(args.query, args.report)
    output = {
        "task_plan": state.get("task_plan", []),
        "route": state.get("route", ""),
        "sql": state.get("sql_query", ""),
        "analysis_result": state.get("analysis_result", {}),
        "evidence": state.get("evidence", []),
        "chart_paths": state.get("chart_paths", []),
        "report_path": state.get("report_path", ""),
        "answer": state.get("answer", ""),
        "status": state.get("execution_status", ""),
        "error": state.get("error", ""),
        "trace": state.get("trace", []),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

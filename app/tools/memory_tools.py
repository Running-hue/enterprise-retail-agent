import json
from datetime import datetime, timezone

from app.config import MEMORY_PATH, ensure_directories
from app.validation.evidence import ExecutionResult


def remember_success(query: str, result: ExecutionResult) -> bool:
    """Persist only evidence-validated success summaries."""
    if result.status != "success" or not result.evidence:
        return False
    ensure_directories()
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), "query": query, "result": result.model_dump(mode="json")}
    with MEMORY_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return True

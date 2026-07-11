from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.config import DATABASE_PATH
from app.graph.workflow import graph, run_workflow


WorkflowCallable = Callable[[str, bool, Path], dict[str, Any]]


def get_workflow() -> WorkflowCallable:
    """Return the existing workflow runner; its module-level graph is compiled once."""
    _ = graph
    return run_workflow


def get_database_path() -> Path:
    """Backend-owned database path; never accepted from an API request."""
    return DATABASE_PATH

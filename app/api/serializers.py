from datetime import date, datetime
from decimal import Decimal
import math
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel


WINDOWS_PATH = re.compile(r"(?i)(?:[a-z]:[\\/])[^\s\"']+")


def sanitize_text(value: str) -> str:
    """Remove local absolute paths and sensitive configuration references."""
    cleaned = WINDOWS_PATH.sub("[local path hidden]", value)
    cleaned = re.sub(r"(?i)DASHSCOPE_API_KEY\s*[=:]\s*\S+", "DASHSCOPE_API_KEY=[hidden]", cleaned)
    return cleaned.replace(".env", "[environment file]")


def to_json_safe(value: Any) -> Any:
    """Convert workflow objects to strict JSON-compatible values."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, Path):
        return value.name
    if isinstance(value, BaseModel):
        return to_json_safe(value.model_dump())
    if isinstance(value, pd.DataFrame):
        return to_json_safe(value.to_dict("records"))
    if isinstance(value, pd.Series):
        return to_json_safe(value.to_list())
    if isinstance(value, np.generic):
        return to_json_safe(value.item())
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        return {str(key): to_json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_json_safe(item) for item in value]
    if isinstance(value, int):
        return value
    return sanitize_text(str(value))

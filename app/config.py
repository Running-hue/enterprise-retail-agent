from pathlib import Path
import os

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
RAW_DATA_PATH = DATA_DIR / "raw" / "online_retail.csv"
PROCESSED_DATA_PATH = DATA_DIR / "processed" / "online_retail_clean.csv"
DATABASE_PATH = ROOT_DIR / "database" / "retail.db"
CHART_DIR = ROOT_DIR / "outputs" / "charts"
REPORT_DIR = ROOT_DIR / "outputs" / "reports"
MEMORY_PATH = ROOT_DIR / "outputs" / "success_memory.jsonl"


def ensure_directories() -> None:
    for path in (RAW_DATA_PATH.parent, PROCESSED_DATA_PATH.parent, DATABASE_PATH.parent, CHART_DIR, REPORT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict[str, str]:
    load_dotenv(ROOT_DIR / ".env")
    return {
        "api_key": os.getenv("DASHSCOPE_API_KEY", ""),
        "base_url": os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        ),
        "model": os.getenv("QWEN_MODEL", "qwen-plus"),
        "agent_mode": os.getenv("AGENT_MODE", "qwen").strip().lower(),
    }


def get_agent_mode() -> str:
    mode = os.getenv("AGENT_MODE", "qwen").strip().lower()
    if mode not in {"qwen", "rules"}:
        raise ValueError("AGENT_MODE must be 'qwen' or 'rules'")
    return mode

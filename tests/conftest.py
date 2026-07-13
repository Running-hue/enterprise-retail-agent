from pathlib import Path

import pytest

from scripts.build_database import build_database
from scripts.clean_data import clean_retail_data


@pytest.fixture(autouse=True)
def rules_mode(monkeypatch):
    """Ordinary pytest is strictly offline and never calls Qwen."""
    monkeypatch.setenv("AGENT_MODE", "rules")


@pytest.fixture()
def retail_db(tmp_path: Path) -> Path:
    raw = Path(__file__).parent / "fixtures" / "retail_fixture.csv"
    clean = tmp_path / "clean.csv"
    database = tmp_path / "retail.db"
    clean_retail_data(raw, clean)
    build_database(clean, database)
    return database

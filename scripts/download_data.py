import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import RAW_DATA_PATH, ensure_directories


def download_online_retail(use_fixture: bool = False) -> Path:
    """Download UCI dataset 352, or explicitly copy the test fixture."""
    ensure_directories()
    if use_fixture:
        fixture = ROOT / "tests" / "fixtures" / "retail_fixture.csv"
        pd.read_csv(fixture).to_csv(RAW_DATA_PATH, index=False)
        print(f"TEST FIXTURE copied to {RAW_DATA_PATH}; this is not the full UCI dataset.")
        return RAW_DATA_PATH

    try:
        from ucimlrepo import fetch_ucirepo

        dataset = fetch_ucirepo(id=352)
        frame = dataset.data.original
        if frame is None or frame.empty:
            raise RuntimeError("UCI returned no rows")
        frame.to_csv(RAW_DATA_PATH, index=False)
        print(f"Downloaded {len(frame):,} rows to {RAW_DATA_PATH}")
        return RAW_DATA_PATH
    except Exception as exc:
        print(f"Download failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("For offline development only, run: python scripts/download_data.py --use-fixture", file=sys.stderr)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-fixture", action="store_true", help="Use deterministic test data, not UCI production data")
    args = parser.parse_args()
    download_online_retail(args.use_fixture)

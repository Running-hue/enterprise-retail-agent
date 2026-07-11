import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import PROCESSED_DATA_PATH, RAW_DATA_PATH, ensure_directories


def snake_case(name: str) -> str:
    value = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name.replace(" ", "_"))
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", value).lower()


def clean_retail_data(source: Path = RAW_DATA_PATH, destination: Path = PROCESSED_DATA_PATH) -> pd.DataFrame:
    """Clean raw Online Retail transactions and retain explicit returns."""
    ensure_directories()
    frame = pd.read_csv(source)
    original_rows = len(frame)
    frame.columns = [snake_case(column) for column in frame.columns]
    required = {
        "invoice_no", "stock_code", "description", "quantity", "invoice_date",
        "unit_price", "customer_id", "country",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"], errors="coerce")
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="coerce")
    frame["unit_price"] = pd.to_numeric(frame["unit_price"], errors="coerce")
    frame["is_return"] = frame["invoice_no"].astype(str).str.upper().str.startswith("C") | (frame["quantity"] < 0)
    frame = frame.dropna(subset=["invoice_date", "quantity", "unit_price", "invoice_no", "stock_code", "country"])
    frame = frame[(frame["unit_price"] > 0) & (frame["quantity"] != 0)].copy()
    frame["customer_id"] = frame["customer_id"].astype("string").fillna("guest")
    frame["description"] = frame["description"].astype("string").fillna("Unknown product")
    frame["line_revenue"] = frame["quantity"] * frame["unit_price"]
    frame = frame.sort_values("invoice_date").reset_index(drop=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(destination, index=False)

    print(f"Original rows: {original_rows}")
    print(f"Clean rows: {len(frame)}")
    print(f"Date range: {frame['invoice_date'].min()} -> {frame['invoice_date'].max()}")
    print(f"Countries: {frame['country'].nunique()}")
    print(f"Customers: {frame.loc[frame['customer_id'] != 'guest', 'customer_id'].nunique()}")
    print(f"Products: {frame['stock_code'].nunique()}")
    print(f"Return ratio: {frame['is_return'].mean():.2%}")
    return frame


if __name__ == "__main__":
    clean_retail_data()

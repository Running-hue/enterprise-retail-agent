"""Central business rules for excluding non-merchandise transaction lines."""

from __future__ import annotations

import pandas as pd


NON_PRODUCT_STOCK_CODES = frozenset({
    "AMAZONFEE", "B", "BANK CHARGES", "C2", "CRUK", "D", "DOT", "M",
    "PADS", "POST", "S",
})

NON_PRODUCT_DESCRIPTION_PATTERNS = (
    "POSTAGE", "CARRIAGE", "BANK CHARGE", "AMAZON FEE", "AMAZONFEE",
    "DISCOUNT", "MANUAL", "ADJUST", "CORRECTION", "COMMISSION",
)

PRODUCT_FILTER_DESCRIPTION = (
    "已排除邮费、折扣、手续费和人工调整记录"
)


def product_line_mask(frame: pd.DataFrame) -> pd.Series:
    """Return a reusable mask selecting genuine merchandise rows."""
    stock_codes = frame["stock_code"].fillna("").astype(str).str.strip().str.upper()
    descriptions = frame["description"].fillna("").astype(str).str.strip().str.upper()
    description_pattern = "|".join(NON_PRODUCT_DESCRIPTION_PATTERNS)
    return ~stock_codes.isin(NON_PRODUCT_STOCK_CODES) & ~descriptions.str.contains(
        description_pattern, regex=True, na=False
    )


def filter_product_lines(frame: pd.DataFrame) -> pd.DataFrame:
    """Return merchandise rows without mutating the caller's frame."""
    return frame.loc[product_line_mask(frame)].copy()

from pathlib import Path
from typing import Any, Literal
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from app.config import CHART_DIR, DATABASE_PATH, ensure_directories
from app.validation.evidence import ExecutionEvidence, ExecutionResult
from app.validation.numeric import format_numeric_value, quantize_money, quantize_percentage
from app.tools.product_filters import PRODUCT_FILTER_DESCRIPTION, filter_product_lines


def _read(sql: str, params: tuple = (), database_path: Path = DATABASE_PATH) -> pd.DataFrame:
    with sqlite3.connect(database_path) as connection:
        return pd.read_sql_query(sql, connection, params=params)


def _empty(tool: str, message: str) -> ExecutionResult:
    return ExecutionResult(status="incomplete", errors=[f"{tool}: {message}"])


def _chart(frame: pd.DataFrame, x: str, y: str, title: str, filename: str) -> str:
    ensure_directories()
    path = CHART_DIR / filename
    axis = frame.plot(x=x, y=y, kind="line", marker="o", title=title, figsize=(8, 4))
    axis.set_ylabel(y.replace("_", " ").title())
    axis.figure.tight_layout()
    axis.figure.savefig(path, dpi=140)
    plt.close(axis.figure)
    return str(path)


def analyze_sales_trend(
    country: str | None = None,
    frequency: Literal["day", "week", "month"] = "month",
    months: int | None = None,
    database_path: Path = DATABASE_PATH,
) -> ExecutionResult:
    """Calculate sales trend, period change, moving average, and direction."""
    where, params = "WHERE is_return = 0", []
    if country:
        where += " AND country = ?"
        params.append(country)
    frame = _read(f"SELECT invoice_date, line_revenue FROM transactions {where}", tuple(params), database_path)
    if frame.empty:
        return _empty("analyze_sales_trend", "no matching transactions")
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"])
    if months:
        cutoff = frame["invoice_date"].max() - pd.DateOffset(months=months)
        frame = frame[frame["invoice_date"] >= cutoff]
    rules = {"day": "D", "week": "W", "month": "ME"}
    series = frame.set_index("invoice_date")["line_revenue"].resample(rules[frequency]).sum()
    result = series.rename("revenue").reset_index()
    result["period_change_pct"] = result["revenue"].pct_change().replace([np.inf, -np.inf], np.nan) * 100
    result["moving_average"] = result["revenue"].rolling(3, min_periods=1).mean()
    direction = "upward" if len(result) > 1 and result["moving_average"].iloc[-1] >= result["moving_average"].iloc[0] else "downward"
    chart = _chart(result, "invoice_date", "revenue", "Sales trend", "sales_trend.png")
    latest_raw = result["revenue"].iloc[-1]
    latest = quantize_money(latest_raw)
    evidence = ExecutionEvidence(
        metric="latest_period_revenue", value=latest, unit="currency", source_tool="analyze_sales_trend",
        source_table="transactions", filters={"country": country, "frequency": frequency, "months": months},
        supporting_data=[{"raw_value": float(latest_raw), "normalized_value": str(latest)}] + result.tail(12).fillna(0).to_dict("records"),
    )
    return ExecutionResult(status="success", answer=f"The {frequency} sales trend is {direction}; latest revenue is {format_numeric_value(latest, 'currency')}.", evidence=[evidence], data=result.fillna(0).to_dict("records"), chart_paths=[chart])


def analyze_country_performance(top_n: int = 10, database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Compare country revenue, orders, customers, average order value, and returns."""
    frame = _read("SELECT country, invoice_no, customer_id, line_revenue, is_return FROM transactions", database_path=database_path)
    if frame.empty:
        return _empty("analyze_country_performance", "no transactions")
    sales = frame[~frame["is_return"].astype(bool)]
    grouped = sales.groupby("country").agg(revenue=("line_revenue", "sum"), orders=("invoice_no", "nunique"), customers=("customer_id", "nunique")).reset_index()
    grouped["average_order_value"] = grouped["revenue"] / grouped["orders"].clip(lower=1)
    returns = frame.groupby("country")["is_return"].mean().rename("return_rate").reset_index()
    grouped = grouped.merge(returns, on="country").sort_values("revenue", ascending=False).head(top_n)
    top = grouped.iloc[0]
    top_revenue = quantize_money(top["revenue"])
    evidence = ExecutionEvidence(metric="top_country_revenue", value=top_revenue, unit="currency", source_tool="analyze_country_performance", source_table="transactions", filters={"top_n": top_n}, supporting_data=[{"country": top["country"], "raw_value": float(top["revenue"]), "normalized_value": str(top_revenue)}] + grouped.to_dict("records"))
    return ExecutionResult(status="success", answer=f"{top['country']} leads with revenue {format_numeric_value(top_revenue, 'currency')}.", evidence=[evidence], data=grouped.to_dict("records"))


def analyze_product_performance(top_n: int = 10, exclude_non_merchandise: bool = True, database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Rank products by sales, quantity, orders, returns, and contribution."""
    frame = _read("SELECT stock_code, description, invoice_no, quantity, line_revenue, is_return FROM transactions", database_path=database_path)
    if frame.empty:
        return _empty("analyze_product_performance", "no transactions")
    original_rows = len(frame)
    if exclude_non_merchandise:
        frame = filter_product_lines(frame)
    if frame.empty:
        return _empty("analyze_product_performance", "no merchandise transactions after non-product filtering")
    grouped = frame.groupby(["stock_code", "description"]).agg(revenue=("line_revenue", "sum"), quantity=("quantity", "sum"), orders=("invoice_no", "nunique"), return_rate=("is_return", "mean")).reset_index()
    total = grouped["revenue"].sum()
    grouped["sales_contribution"] = grouped["revenue"] / total if total else 0
    grouped = grouped.sort_values("revenue", ascending=False).head(top_n)
    top = grouped.iloc[0]
    top_revenue = quantize_money(top["revenue"])
    evidence = ExecutionEvidence(metric="top_product_revenue", value=top_revenue, unit="currency", source_tool="analyze_product_performance", source_table="transactions", filters={"top_n": top_n, "exclude_non_merchandise": exclude_non_merchandise, "non_product_filter": PRODUCT_FILTER_DESCRIPTION if exclude_non_merchandise else "disabled"}, supporting_data=[{"stock_code": top["stock_code"], "raw_value": float(top["revenue"]), "normalized_value": str(top_revenue), "filter_description": PRODUCT_FILTER_DESCRIPTION if exclude_non_merchandise else "disabled", "excluded_rows": original_rows - len(frame)}] + grouped.to_dict("records"))
    return ExecutionResult(status="success", answer=f"{top['description']} is the top product with revenue {format_numeric_value(top_revenue, 'currency')}.", evidence=[evidence], data=grouped.to_dict("records"))


def analyze_return_rate(group_by: Literal["country", "product", "month"] = "country", database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Calculate return-line rate by country, product, or month."""
    frame = _read("SELECT country, stock_code, description, invoice_date, is_return FROM transactions", database_path=database_path)
    if frame.empty:
        return _empty("analyze_return_rate", "no transactions")
    if group_by == "month":
        frame["group"] = pd.to_datetime(frame["invoice_date"]).dt.to_period("M").astype(str)
    elif group_by == "product":
        frame["group"] = frame["stock_code"].astype(str) + " - " + frame["description"].astype(str)
    else:
        frame["group"] = frame["country"]
    grouped = frame.groupby("group")["is_return"].agg(return_rate="mean", lines="size").reset_index().sort_values("return_rate", ascending=False)
    top = grouped.iloc[0]
    rate_percent = quantize_percentage(float(top["return_rate"]) * 100)
    evidence = ExecutionEvidence(metric="highest_return_rate_percent", value=rate_percent, unit="percent", source_tool="analyze_return_rate", source_table="transactions", filters={"group_by": group_by}, supporting_data=[{"group": top["group"], "raw_value": float(top["return_rate"]), "normalized_percent": str(rate_percent)}] + grouped.head(20).to_dict("records"))
    return ExecutionResult(status="success", answer=f"{top['group']} has the highest return rate at {format_numeric_value(rate_percent, 'percent')}%.", evidence=[evidence], data=grouped.to_dict("records"))


def perform_rfm_segmentation(database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Create recency, frequency, monetary scores and business segments."""
    frame = _read("SELECT customer_id, invoice_no, invoice_date, line_revenue, is_return FROM transactions WHERE customer_id <> 'guest' AND is_return = 0", database_path=database_path)
    if frame.empty:
        return _empty("perform_rfm_segmentation", "no identified purchasing customers")
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"])
    reference = frame["invoice_date"].max() + pd.Timedelta(days=1)
    rfm = frame.groupby("customer_id").agg(recency=("invoice_date", lambda values: (reference - values.max()).days), frequency=("invoice_no", "nunique"), monetary=("line_revenue", "sum")).reset_index()
    rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), min(5, len(rfm)), labels=False, duplicates="drop")
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), min(5, len(rfm)), labels=False, duplicates="drop")
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), min(5, len(rfm)), labels=False, duplicates="drop")
    for column in ("r_score", "f_score", "m_score"):
        rfm[column] = rfm[column].fillna(0).astype(int) + 1
    max_score = max(1, int(rfm[["r_score", "f_score", "m_score"]].max().max()))
    def segment(row: pd.Series) -> str:
        if row.m_score >= max_score and row.f_score >= max_score - 1: return "high_value"
        if row.f_score >= max_score - 1: return "loyal"
        if row.r_score <= 2 and row.m_score >= 3: return "at_risk"
        if row.r_score >= 3 and row.f_score <= 2: return "potential"
        return "low_value"
    rfm["segment"] = rfm.apply(segment, axis=1)
    segment_names = ["high_value", "loyal", "potential", "at_risk", "low_value"]
    counts = rfm["segment"].value_counts().reindex(segment_names, fill_value=0).astype(int).to_dict()
    total_customers = int(len(rfm))
    date_range = {"start": frame["invoice_date"].min().isoformat(), "end": frame["invoice_date"].max().isoformat()}
    method = "R/F/M quintile scores with deterministic business segment rules"
    evidence = [ExecutionEvidence(
        metric="rfm_total_customers", value=total_customers, unit="customers",
        source_tool="perform_rfm_segmentation", source_table="transactions",
        filters={"identified_customers_only": True},
        supporting_data=[{"total_customers": total_customers, "reference_date": reference.isoformat(), "date_range": date_range, "method": method}],
    )]
    evidence.extend(
        ExecutionEvidence(
            metric=f"rfm_segment_count.{segment_name}", value=int(counts[segment_name]), unit="customers",
            source_tool="perform_rfm_segmentation", source_table="transactions",
            filters={"segment": segment_name, "identified_customers_only": True},
            supporting_data=[{"segment": segment_name, "customer_count": int(counts[segment_name]), "total_customers": total_customers, "reference_date": reference.isoformat(), "date_range": date_range, "method": method}],
        )
        for segment_name in segment_names
    )
    count_text = ", ".join(f"{name}={counts[name]}" for name in segment_names)
    return ExecutionResult(status="success", answer=f"RFM segmented {total_customers} customers: {count_text}.", evidence=evidence, data=rfm.to_dict("records"))


def detect_sales_anomalies(method: Literal["iqr", "robust_z"] = "iqr", database_path: Path = DATABASE_PATH) -> ExecutionResult:
    """Detect unusual daily sales using IQR or robust Z-score."""
    frame = _read("SELECT sale_date, revenue FROM daily_sales ORDER BY sale_date", database_path=database_path)
    if frame.empty:
        return _empty("detect_sales_anomalies", "no daily sales")
    values = frame["revenue"].astype(float)
    if method == "robust_z":
        median, mad = values.median(), np.median(np.abs(values - values.median()))
        score = 0.6745 * (values - median) / (mad or 1)
        mask = score.abs() > 3.5
        frame["reason"] = score.map(lambda value: f"robust_z={value:.2f}")
    else:
        q1, q3 = values.quantile([0.25, 0.75]); iqr = q3 - q1
        low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (values < low) | (values > high)
        frame["reason"] = frame["revenue"].map(lambda value: f"outside IQR bounds [{low:.2f}, {high:.2f}]")
    anomalies = frame[mask]
    evidence = ExecutionEvidence(metric="anomaly_count", value=len(anomalies), unit="days", source_tool="detect_sales_anomalies", source_table="daily_sales", filters={"method": method}, supporting_data=anomalies.to_dict("records"))
    return ExecutionResult(status="success", answer=f"Detected {len(anomalies)} anomalous sales days using {method}.", evidence=[evidence], data=anomalies.to_dict("records"))


ANALYSIS_TOOLS = {
    "sales_trend": analyze_sales_trend,
    "country_performance": analyze_country_performance,
    "product_performance": analyze_product_performance,
    "return_rate": analyze_return_rate,
    "rfm": perform_rfm_segmentation,
    "anomaly_detection": detect_sales_anomalies,
}

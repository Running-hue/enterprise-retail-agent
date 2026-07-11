import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import DATABASE_PATH, PROCESSED_DATA_PATH, ensure_directories


def build_database(source: Path = PROCESSED_DATA_PATH, destination: Path = DATABASE_PATH) -> Path:
    """Safely rebuild the retail SQLite database from clean transactions."""
    ensure_directories()
    frame = pd.read_csv(source, parse_dates=["invoice_date"])
    if frame.empty:
        raise ValueError("Processed dataset is empty")
    destination.unlink(missing_ok=True)
    with sqlite3.connect(destination) as connection:
        frame.to_sql("transactions", connection, index=False, if_exists="replace")

        customers = frame.groupby("customer_id", dropna=False).agg(
            country=("country", "last"),
            first_purchase=("invoice_date", "min"),
            last_purchase=("invoice_date", "max"),
            order_count=("invoice_no", "nunique"),
            net_revenue=("line_revenue", "sum"),
        ).reset_index()
        customers.to_sql("customers", connection, index=False, if_exists="replace")

        products = frame.groupby(["stock_code", "description"], dropna=False).agg(
            quantity=("quantity", "sum"),
            order_count=("invoice_no", "nunique"),
            net_revenue=("line_revenue", "sum"),
            return_lines=("is_return", "sum"),
        ).reset_index()
        products.to_sql("products", connection, index=False, if_exists="replace")

        sales = frame.loc[~frame["is_return"]].copy()
        daily = sales.assign(sale_date=sales["invoice_date"].dt.date.astype(str)).groupby("sale_date").agg(
            revenue=("line_revenue", "sum"), orders=("invoice_no", "nunique"), customers=("customer_id", "nunique")
        ).reset_index()
        daily.to_sql("daily_sales", connection, index=False, if_exists="replace")

        monthly = sales.assign(sale_month=sales["invoice_date"].dt.to_period("M").astype(str)).groupby("sale_month").agg(
            revenue=("line_revenue", "sum"), orders=("invoice_no", "nunique"), customers=("customer_id", "nunique")
        ).reset_index()
        monthly.to_sql("monthly_sales", connection, index=False, if_exists="replace")

        for column in ("invoice_date", "customer_id", "stock_code", "country", "invoice_no"):
            connection.execute(f'CREATE INDEX "idx_transactions_{column}" ON transactions("{column}")')

        for table in ("transactions", "customers", "products", "daily_sales", "monthly_sales"):
            count = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
            indexes = [row[1] for row in connection.execute(f'PRAGMA index_list("{table}")')]
            print(f"{table}: rows={count}, columns={columns}, indexes={indexes}")

        null_dates = connection.execute("SELECT COUNT(*) FROM transactions WHERE invoice_date IS NULL").fetchone()[0]
        bad_prices = connection.execute("SELECT COUNT(*) FROM transactions WHERE unit_price <= 0").fetchone()[0]
        print(f"Integrity: null_dates={null_dates}, non_positive_prices={bad_prices}")
    return destination


if __name__ == "__main__":
    build_database()

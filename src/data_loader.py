"""Dataset downloader, cleaning pipelines with EDA audits, and SQLite warehouse builder."""

from __future__ import annotations

import shutil
import sqlite3
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    ECOM_AB_CLEAN_CACHE,
    NON_PRODUCT_CODES,
    ONLINE_RETAIL_ORDERS_CACHE,
    SQLITE_SQL_DIR,
)


def download_file(url: str, dest_path: Path, skip_if_exists: bool = True) -> Path:
    """Download a remote file atomically with a standard User-Agent header."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if skip_if_exists and dest_path.exists() and dest_path.stat().st_size > 0:
        return dest_path

    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (AnalyticsPlatform/1.0)"})
    with urllib.request.urlopen(req, timeout=120) as response, open(tmp_path, "wb") as out:
        shutil.copyfileobj(response, out)
    tmp_path.replace(dest_path)
    return dest_path


def load_and_clean_online_retail(
    raw_path: Path,
    cache_path: Path = ONLINE_RETAIL_ORDERS_CACHE,
    use_cache: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load UCI Online Retail Excel, clean anomalies, aggregate to order level, and audit EDA."""
    audit_cache = cache_path.with_suffix(".audit.json")
    if (
        use_cache
        and cache_path.exists()
        and audit_cache.exists()
        and raw_path.exists()
        and cache_path.stat().st_mtime >= raw_path.stat().st_mtime
    ):
        import json

        orders_df = pd.read_csv(cache_path, parse_dates=["invoice_date"])
        orders_df["invoice_month"] = pd.to_datetime(orders_df["invoice_month"]).dt.strftime(
            "%Y-%m-01"
        )
        with open(audit_cache, encoding="utf-8") as fh:
            audit = json.load(fh)
        return orders_df, audit

    import json

    raw_df = pd.read_excel(raw_path, engine="openpyxl")
    raw_rows = int(len(raw_df))

    df = raw_df.copy()
    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    df["StockCode"] = df["StockCode"].astype(str).str.strip().str.upper()

    is_cancelled = df["InvoiceNo"].str.startswith("C")
    cancelled_rows = int(is_cancelled.sum())
    df = df.loc[~is_cancelled].copy()

    missing_customer_mask = df["CustomerID"].isna()
    missing_customer_rows = int(missing_customer_mask.sum())
    df = df.loc[~missing_customer_mask].copy()

    non_positive_mask = (df["Quantity"] <= 0) | (df["UnitPrice"] <= 0)
    non_positive_rows = int(non_positive_mask.sum())
    df = df.loc[~non_positive_mask].copy()

    non_product_mask = df["StockCode"].isin(NON_PRODUCT_CODES)
    non_product_rows = int(non_product_mask.sum())
    df = df.loc[~non_product_mask].copy()

    dup_before = int(len(df))
    df = df.drop_duplicates()
    duplicate_rows_removed = dup_before - int(len(df))

    df["CustomerID"] = df["CustomerID"].astype(int)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    df["line_revenue"] = df["Quantity"] * df["UnitPrice"]

    orders_df = (
        df.groupby("InvoiceNo", as_index=False)
        .agg(
            customer_id=("CustomerID", "first"),
            invoice_date=("InvoiceDate", "min"),
            country=("Country", "first"),
            order_revenue=("line_revenue", "sum"),
            total_quantity=("Quantity", "sum"),
        )
        .rename(columns={"InvoiceNo": "invoice_no"})
    )
    orders_df["order_revenue"] = orders_df["order_revenue"].round(2)
    orders_df["invoice_month"] = orders_df["invoice_date"].dt.to_period("M").astype(str) + "-01"
    orders_df["is_cancelled"] = 0
    orders_df = orders_df.sort_values(["invoice_date", "invoice_no"]).reset_index(drop=True)

    # Exclude partial final month (Dec 2011 ends Dec 9) flag in audit for transparency
    dec_2011_max = orders_df.loc[
        orders_df["invoice_month"] == "2011-12-01", "invoice_date"
    ].max()

    audit: dict[str, Any] = {
        "dataset_name": "UCI Online Retail",
        "raw_rows": raw_rows,
        "cancelled_rows_removed": cancelled_rows,
        "missing_customer_rows_removed": missing_customer_rows,
        "non_positive_qty_or_price_removed": non_positive_rows,
        "non_product_stockcode_removed": non_product_rows,
        "duplicate_rows_removed": duplicate_rows_removed,
        "clean_line_items": int(len(df)),
        "clean_orders": int(len(orders_df)),
        "unique_customers": int(orders_df["customer_id"].nunique()),
        "unique_countries": int(orders_df["country"].nunique()),
        "uk_order_share_pct": round(float((orders_df["country"] == "United Kingdom").mean() * 100), 2),
        "date_min": orders_df["invoice_date"].min().strftime("%Y-%m-%d"),
        "date_max": orders_df["invoice_date"].max().strftime("%Y-%m-%d"),
        "partial_final_month_note": (
            f"2011-12 ends on {dec_2011_max.strftime('%Y-%m-%d')}"
            if pd.notna(dec_2011_max)
            else "none"
        ),
        "total_net_revenue": round(float(orders_df["order_revenue"].sum()), 2),
        "avg_order_value": round(float(orders_df["order_revenue"].mean()), 2),
        "median_order_value": round(float(orders_df["order_revenue"].median()), 2),
    }

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    orders_df.to_csv(cache_path, index=False)
    with open(audit_cache, "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=2)

    return orders_df, audit


def build_sqlite_warehouse(orders_df: pd.DataFrame, db_path: Path) -> None:
    """Create SQLite analytics warehouse from schema.sql and bulk-load customers & orders."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = (SQLITE_SQL_DIR / "schema.sql").read_text(encoding="utf-8")

    customers_df = (
        orders_df.sort_values("invoice_date")
        .groupby("customer_id", as_index=False)
        .agg(
            country=("country", "first"),
            first_order_date=("invoice_date", "min"),
        )
    )
    customers_load = customers_df.copy()
    customers_load["first_order_date"] = pd.to_datetime(
        customers_load["first_order_date"]
    ).dt.strftime("%Y-%m-%d %H:%M:%S")

    orders_load = orders_df[
        [
            "invoice_no",
            "customer_id",
            "invoice_date",
            "invoice_month",
            "country",
            "order_revenue",
            "total_quantity",
            "is_cancelled",
        ]
    ].copy()
    orders_load["invoice_date"] = pd.to_datetime(orders_load["invoice_date"]).dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    orders_load["invoice_month"] = pd.to_datetime(orders_load["invoice_month"]).dt.strftime(
        "%Y-%m-%d"
    )

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)
        customers_load.to_sql("customers", conn, if_exists="append", index=False)
        orders_load.to_sql("orders", conn, if_exists="append", index=False)
        conn.commit()


def load_cookie_cats(raw_path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load Cookie Cats A/B dataset and audit row integrity and sum_gamerounds outliers."""
    df = pd.read_csv(raw_path)
    df["retention_1"] = df["retention_1"].astype(bool)
    df["retention_7"] = df["retention_7"].astype(bool)

    dup_users = int(df["userid"].duplicated().sum())
    p999 = float(np.percentile(df["sum_gamerounds"], 99.9))
    max_rounds = int(df["sum_gamerounds"].max())
    outliers_above_p999 = int((df["sum_gamerounds"] > p999).sum())

    audit: dict[str, Any] = {
        "dataset_name": "Cookie Cats Mobile Game A/B",
        "raw_rows": int(len(df)),
        "unique_users": int(df["userid"].nunique()),
        "duplicate_users": dup_users,
        "missing_values": int(df.isna().sum().sum()),
        "group_counts": {str(k): int(v) for k, v in df["version"].value_counts().items()},
        "sum_gamerounds_mean": round(float(df["sum_gamerounds"].mean()), 2),
        "sum_gamerounds_median": round(float(df["sum_gamerounds"].median()), 2),
        "sum_gamerounds_p999": round(p999, 2),
        "sum_gamerounds_max": max_rounds,
        "outliers_above_p999": outliers_above_p999,
        "zero_round_players": int((df["sum_gamerounds"] == 0).sum()),
    }
    return df, audit


def load_ecom_ab_data(
    raw_path: Path,
    clean_cache_path: Path = ECOM_AB_CLEAN_CACHE,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load Udacity E-Commerce A/B dataset, audit group/page mismatches & duplicates, and clean."""
    raw_df = pd.read_csv(raw_path)
    raw_rows = int(len(raw_df))

    raw_group_counts = {str(k): int(v) for k, v in raw_df["group"].value_counts().items()}

    mismatch_mask = (
        ((raw_df["group"] == "control") & (raw_df["landing_page"] != "old_page"))
        | ((raw_df["group"] == "treatment") & (raw_df["landing_page"] != "new_page"))
    )
    mismatch_rows = int(mismatch_mask.sum())

    df = raw_df.loc[~mismatch_mask].copy()
    dup_users_after_mismatch = int(df["user_id"].duplicated().sum())
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").drop_duplicates(subset=["user_id"], keep="first").reset_index(
        drop=True
    )

    clean_group_counts = {str(k): int(v) for k, v in df["group"].value_counts().items()}

    clean_cache_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(clean_cache_path, index=False)

    audit: dict[str, Any] = {
        "dataset_name": "E-Commerce Landing Page A/B (ab_data)",
        "raw_rows": raw_rows,
        "raw_group_counts": raw_group_counts,
        "mismatch_rows_removed": mismatch_rows,
        "mismatch_rate_pct": round(mismatch_rows / raw_rows * 100, 3),
        "duplicate_users_removed": dup_users_after_mismatch,
        "clean_rows": int(len(df)),
        "clean_unique_users": int(df["user_id"].nunique()),
        "clean_group_counts": clean_group_counts,
        "date_min": df["timestamp"].min().strftime("%Y-%m-%d"),
        "date_max": df["timestamp"].max().strftime("%Y-%m-%d"),
        "duration_days": int((df["timestamp"].max() - df["timestamp"].min()).days) + 1,
        "overall_conversion_rate": round(float(df["converted"].mean()), 5),
    }
    return df, audit

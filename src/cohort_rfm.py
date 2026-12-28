"""SQL-driven RFM segmentation, Cohort Retention, ARPU & Cumulative LTV analytics."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import BI_EXPORTS_DIR, SQLITE_DB_PATH, SQLITE_SQL_DIR

CRM_PLAYBOOK: dict[str, str] = {
    "Champions": "VIP erken erişim, referans (arkadaşını getir) programı, indirim yerine özel deneyim.",
    "Loyal Customers": "Sadakat puanı çarpanı, çapraz satış (bundle) ve yıllık üyelik teklifi.",
    "Potential Loyalist": "2./3. siparişe özel kademeli teşvik ve kişiselleştirilmiş ürün önerileri.",
    "New Customers": "İlk 30 gün onboarding akışı, kullanım rehberi ve düşük eşikli hoş geldin teklifi.",
    "Promising": "Marka hikayesi ve sosyal kanıt içerikleriyle tekrar ziyaret tetikleme.",
    "Need Attention": "Sınırlı süreli kişiselleştirilmiş hatırlatma ve sepet/kategori bazlı kupon.",
    "About to Sleep": "Yeniden kazanım e-postası, en çok satan kategori vitrinleri ve push hatırlatma.",
    "At Risk": "Yüksek öncelikli kazanım (win-back) kampanyası, memnuniyet anketi ve özel indirim.",
    "Cant Lose Them": "Birebir CRM iletişimi, yüksek değerli kayıp önleme teklifi ve kök neden analizi.",
    "Hibernating": "Düşük maliyetli toplu hatırlatma; yanıt yoksa reklam bütçesi optimizasyonu.",
    "Lost": "Minimum bütçeyle son deneme kampanyası; ardından suppression listesine alma.",
}


def _read_sql(filename: str) -> str:
    return (SQLITE_SQL_DIR / filename).read_text(encoding="utf-8")


def run_rfm_analysis(db_path: Path = SQLITE_DB_PATH) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute SQL RFM query and return (customer_rfm_df, segment_summary_df)."""
    query = _read_sql("rfm.sql")
    with sqlite3.connect(db_path) as conn:
        rfm_df = pd.read_sql_query(query, conn)

    total_customers = len(rfm_df)
    total_revenue = float(rfm_df["monetary"].sum())

    summary = (
        rfm_df.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            total_revenue=("monetary", "sum"),
            avg_order_value=("avg_order_value", "mean"),
            repeat_rate=("frequency", lambda s: float((s >= 2).mean())),
        )
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    summary["customer_share_pct"] = (summary["customers"] / total_customers * 100.0).round(2)
    summary["revenue_share_pct"] = (summary["total_revenue"] / total_revenue * 100.0).round(2)
    summary["avg_recency_days"] = summary["avg_recency_days"].round(1)
    summary["avg_frequency"] = summary["avg_frequency"].round(2)
    summary["avg_monetary"] = summary["avg_monetary"].round(2)
    summary["total_revenue"] = summary["total_revenue"].round(2)
    summary["avg_order_value"] = summary["avg_order_value"].round(2)
    summary["repeat_rate_pct"] = (summary["repeat_rate"] * 100.0).round(2)
    summary = summary.drop(columns=["repeat_rate"])
    summary["crm_action"] = summary["segment"].map(CRM_PLAYBOOK).fillna("Özel segment değerlendirmesi.")
    return rfm_df, summary


def run_cohort_analysis(
    db_path: Path = SQLITE_DB_PATH,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Execute SQL cohort query and return (cohort_long, retention_pivot, ltv_pivot, summary)."""
    query = _read_sql("cohort.sql")
    with sqlite3.connect(db_path) as conn:
        cohort_df = pd.read_sql_query(query, conn)

    retention_pivot = cohort_df.pivot(
        index="cohort_month", columns="cohort_index", values="retention_rate"
    )
    ltv_pivot = cohort_df.pivot(
        index="cohort_month", columns="cohort_index", values="cumulative_ltv"
    )

    # Weighted average retention & LTV across cohorts that have reached each index
    idx_summary: dict[str, dict[str, float]] = {}
    for idx in (0, 1, 2, 3, 6, 9, 11, 12):
        sub = cohort_df.loc[cohort_df["cohort_index"] == idx]
        if sub.empty:
            continue
        weighted_ret = float(sub["active_customers"].sum() / sub["cohort_size"].sum())
        weighted_ltv = float(
            (sub["cumulative_ltv"] * sub["cohort_size"]).sum() / sub["cohort_size"].sum()
        )
        weighted_arpu = float(sub["period_revenue"].sum() / sub["cohort_size"].sum())
        idx_summary[f"M{idx}"] = {
            "cohorts_observed": int(len(sub)),
            "weighted_retention_pct": round(weighted_ret * 100.0, 2),
            "weighted_arpu": round(weighted_arpu, 2),
            "weighted_cumulative_ltv": round(weighted_ltv, 2),
        }

    summary: dict[str, Any] = {
        "total_cohorts": int(cohort_df["cohort_month"].nunique()),
        "max_cohort_index": int(cohort_df["cohort_index"].max()),
        "milestones": idx_summary,
    }
    return cohort_df, retention_pivot, ltv_pivot, summary


def run_sql_funnel_kpi(db_path: Path = SQLITE_DB_PATH) -> dict[str, Any]:
    """Execute SQL lifecycle funnel and Pareto concentration query."""
    query = _read_sql("funnel_kpi.sql")
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(query, conn)
    row = df.iloc[0]
    return {
        "stage_1_plus_orders": int(row["stage_1_plus_orders"]),
        "stage_2_plus_repeat": int(row["stage_2_plus_repeat"]),
        "stage_4_plus_loyal": int(row["stage_4_plus_loyal"]),
        "stage_top_decile_vip": int(row["stage_top_decile_vip"]),
        "total_net_revenue": float(row["total_net_revenue"]),
        "top_20pct_revenue": float(row["top_20pct_revenue"]),
        "top_20pct_revenue_share_pct": round(float(row["top_20pct_revenue_share"]) * 100.0, 2),
    }


def export_bi_tables(
    rfm_df: pd.DataFrame,
    rfm_summary: pd.DataFrame,
    cohort_df: pd.DataFrame,
    experiment_rows: list[dict[str, Any]],
    export_dir: Path = BI_EXPORTS_DIR,
) -> None:
    """Export BI-ready CSV tables for Power BI / Tableau Public."""
    export_dir.mkdir(parents=True, exist_ok=True)
    rfm_df.to_csv(export_dir / "rfm_customers.csv", index=False)
    rfm_summary.to_csv(export_dir / "rfm_segments.csv", index=False)
    cohort_df.to_csv(export_dir / "cohort_metrics.csv", index=False)
    pd.DataFrame(experiment_rows).to_csv(export_dir / "ab_experiment_summary.csv", index=False)

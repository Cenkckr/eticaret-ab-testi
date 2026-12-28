"""Conversion funnel, segment KPI, and Pareto/Gini revenue concentration calculators."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_funnel(stage_counts: list[tuple[str, int]]) -> pd.DataFrame:
    """Compute step conversion, step drop-off, and cumulative conversion for an ordered funnel."""
    if not stage_counts:
        return pd.DataFrame(
            columns=[
                "stage",
                "users",
                "step_conversion_pct",
                "step_dropoff_pct",
                "cumulative_conversion_pct",
            ]
        )

    base = stage_counts[0][1]
    rows: list[dict[str, Any]] = []
    prev = base
    for idx, (stage, count) in enumerate(stage_counts):
        if idx == 0:
            step_conv = 100.0 if base > 0 else 0.0
            step_drop = 0.0
        else:
            step_conv = (count / prev * 100.0) if prev > 0 else 0.0
            step_drop = 100.0 - step_conv
        cum_conv = (count / base * 100.0) if base > 0 else 0.0
        rows.append(
            {
                "stage": stage,
                "users": int(count),
                "step_conversion_pct": round(step_conv, 2),
                "step_dropoff_pct": round(step_drop, 2),
                "cumulative_conversion_pct": round(cum_conv, 2),
            }
        )
        prev = count
    return pd.DataFrame(rows)


def compute_segment_kpis(
    df: pd.DataFrame,
    segment_col: str,
    revenue_col: str,
    orders_col: str,
    user_col: str,
) -> pd.DataFrame:
    """Aggregate ARPU, AOV, repeat rate, and revenue share by segment."""
    total_rev = float(df[revenue_col].sum())
    agg = (
        df.groupby(segment_col, as_index=False)
        .agg(
            users=(user_col, "nunique"),
            total_orders=(orders_col, "sum"),
            total_revenue=(revenue_col, "sum"),
            repeat_users=(orders_col, lambda s: int((s >= 2).sum())),
        )
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    agg["arpu"] = (agg["total_revenue"] / agg["users"].replace(0, np.nan)).round(2)
    agg["aov"] = (agg["total_revenue"] / agg["total_orders"].replace(0, np.nan)).round(2)
    agg["repeat_rate_pct"] = (agg["repeat_users"] / agg["users"].replace(0, np.nan) * 100.0).round(2)
    agg["revenue_share_pct"] = (
        (agg["total_revenue"] / total_rev * 100.0) if total_rev > 0 else 0.0
    ).round(2)
    agg["total_revenue"] = agg["total_revenue"].round(2)
    return agg


def compute_pareto_concentration(
    customer_revenues: np.ndarray | pd.Series,
    top_pct: float = 0.20,
) -> dict[str, float]:
    """Compute top-share revenue concentration, Gini coefficient, mean and median LTV."""
    arr = np.asarray(customer_revenues, dtype=float)
    arr = arr[arr >= 0]
    if len(arr) == 0 or arr.sum() == 0:
        return {
            "top_pct": top_pct,
            "top_share_pct": 0.0,
            "gini": 0.0,
            "mean_ltv": 0.0,
            "median_ltv": 0.0,
            "mean_to_median_ratio": 0.0,
        }

    sorted_desc = np.sort(arr)[::-1]
    k = max(1, int(np.ceil(len(sorted_desc) * top_pct)))
    top_share = float(sorted_desc[:k].sum() / sorted_desc.sum()) * 100.0

    # Standard Gini coefficient for non-negative values
    sorted_asc = np.sort(arr)
    n = len(sorted_asc)
    idx = np.arange(1, n + 1)
    gini = float((2.0 * np.sum(idx * sorted_asc) / (n * np.sum(sorted_asc))) - (n + 1.0) / n)

    mean_ltv = float(arr.mean())
    median_ltv = float(np.median(arr))
    return {
        "top_pct": round(top_pct * 100.0, 1),
        "top_share_pct": round(top_share, 2),
        "gini": round(gini, 4),
        "mean_ltv": round(mean_ltv, 2),
        "median_ltv": round(median_ltv, 2),
        "mean_to_median_ratio": round(mean_ltv / median_ltv, 2) if median_ltv > 0 else 0.0,
    }


def cookie_cats_engagement_funnel(df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """Build player engagement funnel for each Cookie Cats experiment variant."""
    result: dict[str, list[dict[str, Any]]] = {}
    for variant in ("gate_30", "gate_40"):
        sub = df.loc[df["version"] == variant]
        stages = [
            ("Installed", int(len(sub))),
            ("Played >= 1 Round", int((sub["sum_gamerounds"] >= 1).sum())),
            ("Reached Gate 30 (>= 30)", int((sub["sum_gamerounds"] >= 30).sum())),
            ("D1 Retained", int(sub["retention_1"].sum())),
            ("D7 Retained", int(sub["retention_7"].sum())),
        ]
        result[variant] = compute_funnel(stages).to_dict(orient="records")
    return result

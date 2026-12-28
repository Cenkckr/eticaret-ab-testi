"""Publication-grade Matplotlib visualizations saved under dashboards/assets/."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from src.config import DASHBOARDS_ASSETS_DIR  # noqa: E402

# Accessible, colorblind-friendly palette
NAVY = "#1f4e79"
TEAL = "#1b7f79"
GREEN = "#2ca02c"
RED = "#d62728"
ORANGE = "#e67e22"
SLATE = "#6c757d"
LIGHT_BG = "#f8f9fb"


def _apply_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": LIGHT_BG,
            "axes.edgecolor": "#d0d7de",
            "axes.grid": True,
            "grid.color": "#e5e9f0",
            "grid.linewidth": 0.7,
            "font.family": "DejaVu Sans",
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
        }
    )


def plot_cohort_retention_heatmap(
    retention_pivot: pd.DataFrame,
    out_path: Path = DASHBOARDS_ASSETS_DIR / "01_cohort_retention_heatmap.png",
) -> Path:
    """Annotated monthly cohort retention (%) heatmap."""
    _apply_style()
    data = retention_pivot * 100.0
    fig, ax = plt.subplots(figsize=(12.5, 6.8))
    im = ax.imshow(data.values, cmap="YlGnBu", aspect="auto", vmin=0, vmax=60)

    ax.set_xticks(range(data.shape[1]))
    ax.set_xticklabels([f"M{int(c)}" for c in data.columns])
    ax.set_yticks(range(data.shape[0]))
    ax.set_yticklabels([str(i) for i in data.index])

    for r in range(data.shape[0]):
        for c in range(data.shape[1]):
            val = data.values[r, c]
            if np.isnan(val):
                continue
            txt_color = "white" if val >= 35 or (c == 0 and val >= 99) else "#1f2328"
            ax.text(c, r, f"{val:.0f}%", ha="center", va="center", color=txt_color, fontsize=8.5)

    cbar = fig.colorbar(im, ax=ax, shrink=0.88)
    cbar.set_label("Retention Rate (%)", fontsize=10)
    ax.set_title("UCI Online Retail — Monthly Customer Cohort Retention (%)", pad=12)
    ax.set_xlabel("Months Since First Purchase (Cohort Index)")
    ax.set_ylabel("Acquisition Cohort Month")
    ax.grid(False)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_cohort_cumulative_ltv(
    ltv_pivot: pd.DataFrame,
    cohort_df: pd.DataFrame,
    out_path: Path = DASHBOARDS_ASSETS_DIR / "02_cohort_cumulative_ltv.png",
) -> Path:
    """Cumulative LTV curves for early/key cohorts plus weighted average trajectory."""
    _apply_style()
    fig, ax = plt.subplots(figsize=(11, 5.6))

    colors = plt.cm.tab10(np.linspace(0, 0.9, min(8, len(ltv_pivot))))
    for idx, (cohort, row) in enumerate(ltv_pivot.head(8).iterrows()):
        valid = row.dropna()
        ax.plot(
            valid.index,
            valid.values,
            marker="o",
            markersize=3.5,
            linewidth=1.5,
            alpha=0.72,
            color=colors[idx],
            label=str(cohort),
        )

    # Weighted average LTV curve
    avg_rows = []
    for c_idx, grp in cohort_df.groupby("cohort_index"):
        w_ltv = float((grp["cumulative_ltv"] * grp["cohort_size"]).sum() / grp["cohort_size"].sum())
        avg_rows.append((c_idx, w_ltv))
    avg_df = pd.DataFrame(avg_rows, columns=["cohort_index", "w_ltv"]).sort_values("cohort_index")
    ax.plot(
        avg_df["cohort_index"],
        avg_df["w_ltv"],
        color="black",
        linewidth=2.8,
        linestyle="--",
        label="Weighted Avg LTV",
    )

    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"£{x:,.0f}"))
    ax.set_title("Cumulative LTV by Acquisition Cohort (GBP)", pad=12)
    ax.set_xlabel("Months Since First Purchase (Cohort Index)")
    ax.set_ylabel("Cumulative Revenue per Acquired Customer (LTV)")
    ax.legend(title="Cohort", ncol=3, fontsize=8.5, frameon=True, facecolor="white")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_rfm_segments_overview(
    rfm_summary: pd.DataFrame,
    out_path: Path = DASHBOARDS_ASSETS_DIR / "03_rfm_segments_overview.png",
) -> Path:
    """Dual-panel RFM segment distribution: Customer Share vs Revenue Share + AOV."""
    _apply_style()
    df = rfm_summary.sort_values("revenue_share_pct", ascending=True).copy()
    y = np.arange(len(df))
    h = 0.38

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 6.2), sharey=True)

    ax1.barh(y + h / 2, df["revenue_share_pct"], height=h, color=NAVY, label="Revenue Share (%)")
    ax1.barh(y - h / 2, df["customer_share_pct"], height=h, color=TEAL, label="Customer Share (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels(df["segment"])
    ax1.set_xlabel("Share of Total (%)")
    ax1.set_title("Customer Count vs. Revenue Share")
    ax1.legend(loc="lower right", frameon=True, facecolor="white")
    for idx, row in df.reset_index(drop=True).iterrows():
        ax1.text(
            row["revenue_share_pct"] + 0.5,
            idx + h / 2,
            f"{row['revenue_share_pct']:.1f}%",
            va="center",
            fontsize=8,
            color=NAVY,
        )

    ax2.barh(y, df["avg_monetary"], height=0.62, color=ORANGE, alpha=0.88)
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"£{x:,.0f}"))
    ax2.set_xlabel("Average Monetary Value per Customer (GBP)")
    ax2.set_title("Avg. Customer Spend (LTV) by RFM Segment")
    for idx, row in df.reset_index(drop=True).iterrows():
        ax2.text(
            row["avg_monetary"] + df["avg_monetary"].max() * 0.015,
            idx,
            f"£{row['avg_monetary']:,.0f} (n={int(row['customers'])})",
            va="center",
            fontsize=8,
            color="#2c3e50",
        )
    ax2.set_xlim(0, df["avg_monetary"].max() * 1.32)

    fig.suptitle("SQL RFM Customer Segmentation — UCI Online Retail", fontsize=13.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_cookie_cats_ab_decision(
    cc_results: dict[str, Any],
    cc_df: pd.DataFrame,
    out_path: Path = DASHBOARDS_ASSETS_DIR / "04_cookie_cats_ab_decision.png",
) -> Path:
    """3-panel Cookie Cats A/B decision dashboard."""
    _apply_style()
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2))

    # Panel 1: D1 & D7 Retention lift with 95% CI (in percentage points)
    d1 = cc_results["retention_1_ztest"]
    d7 = cc_results["retention_7_ztest"]
    metrics = ["D1 Retention\n(gate_40 - gate_30)", "D7 Retention\n(gate_40 - gate_30)"]
    lifts = [d1["abs_lift"] * 100.0, d7["abs_lift"] * 100.0]
    err_low = [lifts[0] - d1["ci_low"] * 100.0, lifts[1] - d7["ci_low"] * 100.0]
    err_high = [d1["ci_high"] * 100.0 - lifts[0], d7["ci_high"] * 100.0 - lifts[1]]
    bar_colors = [SLATE if not d1["is_significant"] else RED, RED if d7["abs_lift"] < 0 else GREEN]

    axes[0].axhline(0, color="#333333", linewidth=1.0, linestyle="--")
    axes[0].errorbar(
        [0, 1],
        lifts,
        yerr=[err_low, err_high],
        fmt="o",
        markersize=9,
        capsize=6,
        linewidth=2.2,
        color=NAVY,
        ecolor=bar_colors[1],
    )
    for i, (m_val, hi_val, p_val) in enumerate(
        zip(lifts, err_high, [d1["p_value"], d7["p_value"]])
    ):
        axes[0].annotate(
            f"{m_val:+.2f} pp\n(p={p_val:.4f})",
            xy=(i, m_val),
            xytext=(i, m_val + hi_val + 0.10),
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )
    axes[0].set_xticks([0, 1])
    axes[0].set_xticklabels(metrics)
    axes[0].set_ylabel("Absolute Difference (Percentage Points)")
    axes[0].set_title("Retention Effect Size & 95% CI")
    axes[0].set_ylim(min(d1["ci_low"], d7["ci_low"]) * 100 - 0.45, 0.75)

    # Panel 2: Bayesian posterior density for D7 lift (Beta draws)
    rng = np.random.default_rng(42)
    da = rng.beta(1 + d7["conv_a"], 1 + d7["n_a"] - d7["conv_a"], size=40000)
    db = rng.beta(1 + d7["conv_b"], 1 + d7["n_b"] - d7["conv_b"], size=40000)
    diff_pp = (db - da) * 100.0
    axes[1].hist(diff_pp, bins=60, density=True, color=TEAL, alpha=0.65, edgecolor="white")
    axes[1].axvline(0, color=RED, linestyle="--", linewidth=1.6, label="Zero Lift")
    axes[1].axvline(
        float(diff_pp.mean()),
        color=NAVY,
        linewidth=1.8,
        label=f"Mean: {diff_pp.mean():+.2f} pp",
    )
    p_b_wins = cc_results["retention_7_bayesian"]["prob_b_beats_a"] * 100.0
    axes[1].set_title(f"D7 Bayesian Posterior\nP(gate_40 > gate_30) = {p_b_wins:.2f}%")
    axes[1].set_xlabel("D7 Lift: gate_40 - gate_30 (pp)")
    axes[1].set_ylabel("Posterior Density")
    axes[1].legend(fontsize=8.5, frameon=True, facecolor="white")

    # Panel 3: Engagement funnel gate_30 vs gate_40
    funnel = cc_results["engagement_funnel"]
    labels = [r["stage"].replace(" (", "\n(") for r in funnel["gate_30"]]
    g30_vals = [r["cumulative_conversion_pct"] for r in funnel["gate_30"]]
    g40_vals = [r["cumulative_conversion_pct"] for r in funnel["gate_40"]]
    x = np.arange(len(labels))
    w = 0.36
    axes[2].bar(x - w / 2, g30_vals, width=w, color=NAVY, label="gate_30 (control)")
    axes[2].bar(x + w / 2, g40_vals, width=w, color=ORANGE, label="gate_40 (treatment)")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(labels, fontsize=7.8, rotation=15, ha="right")
    axes[2].set_ylabel("% of Installed Players")
    axes[2].set_title("Engagement Funnel by Variant")
    axes[2].legend(fontsize=8.5, frameon=True, facecolor="white")

    decision = cc_results["decision"]["status"]
    fig.suptitle(
        f"Cookie Cats A/B Test (n={len(cc_df):,}) — Decision: {decision}",
        fontsize=13.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_ecom_ab_sequential_peeking(
    seq_df: pd.DataFrame,
    mde_df: pd.DataFrame,
    ecom_results: dict[str, Any],
    out_path: Path = DASHBOARDS_ASSETS_DIR / "05_ecom_ab_sequential_peeking.png",
) -> Path:
    """2-panel E-Commerce A/B sequential O'Brien-Fleming trajectory + MDE power curve."""
    _apply_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))

    days = seq_df["day"]
    ax1.plot(days, seq_df["z_stat"], color=NAVY, linewidth=2.2, marker="o", markersize=3.5, label="Cumulative Z-stat")
    ax1.plot(days, seq_df["obf_boundary"], color=RED, linestyle="--", linewidth=1.6, label="O'Brien-Fleming (+)")
    ax1.plot(days, -seq_df["obf_boundary"], color=RED, linestyle="--", linewidth=1.6, label="O'Brien-Fleming (-)")
    ax1.axhline(1.96, color=ORANGE, linestyle=":", linewidth=1.4, label="Naive α=0.05 (±1.96)")
    ax1.axhline(-1.96, color=ORANGE, linestyle=":", linewidth=1.4)
    ax1.axhline(0, color="#666666", linewidth=0.8)
    ax1.set_ylim(-6.5, 6.5)
    ax1.set_xlabel("Experiment Day")
    ax1.set_ylabel("Cumulative Z-Statistic (new_page - old_page)")
    ax1.set_title("Sequential Monitoring vs. Naive Peeking")
    ax1.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white")

    ax2.plot(mde_df["n_per_variant"] / 1000.0, mde_df["mde_relative_pct"], color=TEAL, linewidth=2.4, marker="s", markersize=4)
    ax2.fill_between(mde_df["n_per_variant"] / 1000.0, mde_df["mde_relative_pct"], color=TEAL, alpha=0.14)
    actual_n_k = ecom_results["conversion_ztest"]["n_a"] / 1000.0
    ax2.axvline(actual_n_k, color=NAVY, linestyle="--", linewidth=1.5, label=f"Actual n/arm ≈ {actual_n_k:.0f}k")
    ax2.set_xlabel("Sample Size per Variant (Thousands)")
    ax2.set_ylabel("Min. Detectable Relative Lift (%)")
    ax2.set_title("MDE Curve (80% Power, α=0.05, Baseline ≈ 12%)")
    ax2.legend(fontsize=8.5, frameon=True, facecolor="white")

    decision = ecom_results["decision"]["status"]
    fig.suptitle(
        f"E-Commerce Landing Page A/B Test (ab_data) — Decision: {decision}",
        fontsize=13.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_cuped_variance_reduction(
    cuped_result: dict[str, Any],
    pre_spend: np.ndarray,
    post_spend: np.ndarray,
    out_path: Path = DASHBOARDS_ASSETS_DIR / "06_cuped_variance_reduction.png",
) -> Path:
    """2-panel CUPED real UCI Online Retail H1→H2 variance reduction benchmark."""
    _apply_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))

    raw_t = cuped_result["raw_test"]
    cup_t = cuped_result["cuped_test"]
    labels = ["Raw Welch\n(Unadjusted)", "CUPED Welch\n(H1 Covariate)"]
    means = [raw_t["abs_diff"], cup_t["abs_diff"]]
    err_low = [means[0] - raw_t["ci_low"], means[1] - cup_t["ci_low"]]
    err_high = [raw_t["ci_high"] - means[0], cup_t["ci_high"] - means[1]]

    ax1.axhline(0, color="#444444", linestyle="--", linewidth=1.0)
    ax1.errorbar(
        [0, 1],
        means,
        yerr=[err_low, err_high],
        fmt="o",
        markersize=9,
        capsize=8,
        linewidth=2.4,
        color=NAVY,
        ecolor=TEAL,
    )
    ax1.set_xticks([0, 1])
    ax1.set_xticklabels(labels)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"£{x:,.0f}"))
    ax1.set_ylabel("A/A Estimated Difference (95% CI)")
    ax1.set_title(
        f"95% CI Width Reduction: {cuped_result['ci_width_reduction_pct']:.1f}%\n"
        f"(Variance -{cuped_result['variance_reduction_pct']:.1f}% | "
        f"{cuped_result['effective_sample_multiplier']:.2f}× effective sample)"
    )

    # Scatter of H1 vs H2 spend (log1p transformed for readability of skewed retail spend)
    lx = np.log1p(pre_spend)
    ly = np.log1p(post_spend)
    ax2.scatter(lx, ly, alpha=0.28, s=14, color=NAVY, edgecolors="none")
    slope, intercept = np.polyfit(lx, ly, 1)
    xs = np.linspace(lx.min(), lx.max(), 100)
    ax2.plot(xs, slope * xs + intercept, color=ORANGE, linewidth=2.2, label=f"r(H1,H2) = {cuped_result['corr_xy']:.3f} (linear)")
    ax2.set_xlabel("log(1 + H1 Spend £)")
    ax2.set_ylabel("log(1 + H2 Spend £)")
    ax2.set_title("Pre- vs. Post-Period Spend Correlation (Repeat Customers)")
    ax2.legend(fontsize=8.5, frameon=True, facecolor="white")

    fig.suptitle(
        "CUPED Variance Reduction — Real UCI Online Retail H1 → H2 A/A Benchmark",
        fontsize=13.5,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path

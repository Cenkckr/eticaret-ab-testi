"""End-to-end reproducible analytics, SQL cohort/RFM, and A/B testing pipeline.

Usage:
    python -m src.run_pipeline
    python -m src.run_pipeline --skip-download
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from src.ab_engine import (
    adjust_pvalues,
    bayesian_beta_binomial,
    bootstrap_diff_ci,
    check_srm,
    continuous_welch_test,
    make_experiment_decision,
    mann_whitney_test,
    mde_curve,
    power_analysis_proportion,
    proportion_z_test,
    run_cuped_ab_test,
    sequential_daily_trajectory,
)
from src.cohort_rfm import (
    export_bi_tables,
    run_cohort_analysis,
    run_rfm_analysis,
    run_sql_funnel_kpi,
)
from src.config import (
    ANALYSIS_RESULTS_PATH,
    COOKIE_CATS_RAW,
    COOKIE_CATS_URL,
    ECOM_AB_RAW,
    ECOM_AB_URL,
    ONLINE_RETAIL_RAW,
    ONLINE_RETAIL_URL,
    RANDOM_SEED,
    SQLITE_DB_PATH,
    ensure_directories,
)
from src.dashboard_builder import build_interactive_dashboard
from src.data_loader import (
    build_sqlite_warehouse,
    download_file,
    load_and_clean_online_retail,
    load_cookie_cats,
    load_ecom_ab_data,
)
from src.funnel_metrics import (
    compute_funnel,
    compute_pareto_concentration,
    cookie_cats_engagement_funnel,
)
from src.visualizations import (
    plot_cohort_cumulative_ltv,
    plot_cohort_retention_heatmap,
    plot_cookie_cats_ab_decision,
    plot_cuped_variance_reduction,
    plot_ecom_ab_sequential_peeking,
    plot_rfm_segments_overview,
)


def _run_cookie_cats_suite(cc_df: pd.DataFrame, cc_audit: dict[str, Any]) -> dict[str, Any]:
    counts = {str(k): int(v) for k, v in cc_df["version"].value_counts().items()}
    srm = check_srm(counts, expected_ratios={"gate_30": 0.5, "gate_40": 0.5})

    g30 = cc_df.loc[cc_df["version"] == "gate_30"]
    g40 = cc_df.loc[cc_df["version"] == "gate_40"]

    d1_z = proportion_z_test(
        int(g30["retention_1"].sum()),
        len(g30),
        int(g40["retention_1"].sum()),
        len(g40),
        metric="retention_1",
        control_label="gate_30",
        treatment_label="gate_40",
    )
    d7_z = proportion_z_test(
        int(g30["retention_7"].sum()),
        len(g30),
        int(g40["retention_7"].sum()),
        len(g40),
        metric="retention_7",
        control_label="gate_30",
        treatment_label="gate_40",
    )
    d1_bayes = bayesian_beta_binomial(
        int(g30["retention_1"].sum()),
        len(g30),
        int(g40["retention_1"].sum()),
        len(g40),
        metric="retention_1",
    )
    d7_bayes = bayesian_beta_binomial(
        int(g30["retention_7"].sum()),
        len(g30),
        int(g40["retention_7"].sum()),
        len(g40),
        metric="retention_7",
    )

    rounds_raw = continuous_welch_test(
        g30["sum_gamerounds"], g40["sum_gamerounds"], metric="sum_gamerounds_raw"
    )
    p999 = float(np.percentile(cc_df["sum_gamerounds"], 99.9))
    g30_trim = g30.loc[g30["sum_gamerounds"] <= p999, "sum_gamerounds"]
    g40_trim = g40.loc[g40["sum_gamerounds"] <= p999, "sum_gamerounds"]
    rounds_trim = continuous_welch_test(
        g30_trim, g40_trim, metric="sum_gamerounds_trimmed_p999"
    )
    rounds_mw = mann_whitney_test(
        g30["sum_gamerounds"], g40["sum_gamerounds"], metric="sum_gamerounds"
    )
    rounds_boot = bootstrap_diff_ci(
        g30_trim.to_numpy(), g40_trim.to_numpy(), metric="sum_gamerounds_trimmed_mean_diff"
    )

    labels = ["retention_1", "retention_7", "sum_gamerounds_mw", "sum_gamerounds_trimmed_welch"]
    raw_ps = [d1_z.p_value, d7_z.p_value, rounds_mw["p_value"], rounds_trim.p_value]
    bonf = adjust_pvalues(raw_ps, labels, method="bonferroni")
    holm = adjust_pvalues(raw_ps, labels, method="holm")
    bh = adjust_pvalues(raw_ps, labels, method="fdr_bh")

    multitest_rows = []
    for i, label in enumerate(labels):
        multitest_rows.append(
            {
                "metric": label,
                "raw_p_value": round(raw_ps[i], 6),
                "bonferroni_p": round(float(bonf.loc[i, "adjusted_p_value"]), 6),
                "holm_p": round(float(holm.loc[i, "adjusted_p_value"]), 6),
                "fdr_bh_p": round(float(bh.loc[i, "adjusted_p_value"]), 6),
                "fdr_bh_reject": bool(bh.loc[i, "reject_null"]),
            }
        )

    decision = make_experiment_decision(
        srm_result=srm,
        primary_result=d7_z,
        mde_practical=0.0,
        bayesian_result=d7_bayes,
    )
    power_d7 = power_analysis_proportion(baseline_rate=d7_z.rate_a, mde_relative=0.05)

    return {
        "eda_audit": cc_audit,
        "srm": srm.to_dict(),
        "power_plan_d7_5pct_mde": power_d7,
        "retention_1_ztest": d1_z.to_dict(),
        "retention_7_ztest": d7_z.to_dict(),
        "retention_1_bayesian": d1_bayes.to_dict(),
        "retention_7_bayesian": d7_bayes.to_dict(),
        "sum_gamerounds_raw_welch": rounds_raw.to_dict(),
        "sum_gamerounds_trimmed_welch": rounds_trim.to_dict(),
        "sum_gamerounds_mann_whitney": rounds_mw,
        "sum_gamerounds_bootstrap_trimmed": rounds_boot,
        "multiple_testing": multitest_rows,
        "engagement_funnel": cookie_cats_engagement_funnel(cc_df),
        "decision": decision.to_dict(),
    }


def _run_ecom_ab_suite(
    ecom_df: pd.DataFrame, ecom_audit: dict[str, Any]
) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame]:
    srm_raw = check_srm(ecom_audit["raw_group_counts"], expected_ratios={"control": 0.5, "treatment": 0.5})
    srm_clean = check_srm(
        ecom_audit["clean_group_counts"], expected_ratios={"control": 0.5, "treatment": 0.5}
    )

    ctrl = ecom_df.loc[ecom_df["group"] == "control", "converted"]
    trt = ecom_df.loc[ecom_df["group"] == "treatment", "converted"]

    conv_z = proportion_z_test(
        int(trt.sum()) if False else int(ctrl.sum()),
        len(ctrl),
        int(trt.sum()),
        len(trt),
        metric="conversion_rate",
        control_label="control (old_page)",
        treatment_label="treatment (new_page)",
    )
    conv_bayes = bayesian_beta_binomial(
        int(ctrl.sum()), len(ctrl), int(trt.sum()), len(trt), metric="conversion_rate"
    )

    seq_df = sequential_daily_trajectory(
        ecom_df,
        ts_col="timestamp",
        group_col="group",
        metric_col="converted",
        control_label="control",
        treatment_label="treatment",
    )
    mde_df = mde_curve(
        baseline_rate=conv_z.rate_a,
        sample_sizes=[10000, 25000, 50000, 75000, 100000, 145000, 200000, 300000],
    )
    power_plan = power_analysis_proportion(baseline_rate=conv_z.rate_a, mde_relative=0.05)

    decision = make_experiment_decision(
        srm_result=srm_clean,
        primary_result=conv_z,
        mde_practical=0.0,
        bayesian_result=conv_bayes,
    )

    summary = {
        "eda_audit": ecom_audit,
        "srm_raw": srm_raw.to_dict(),
        "srm_clean": srm_clean.to_dict(),
        "power_plan_5pct_mde": power_plan,
        "conversion_ztest": conv_z.to_dict(),
        "conversion_bayesian": conv_bayes.to_dict(),
        "sequential_summary": {
            "days_observed": int(len(seq_df)),
            "naive_peeking_cross_days": int(seq_df["naive_peeking_cross"].sum()),
            "obf_cross_days": int(seq_df["obf_cross"].sum()),
            "first_day_z": float(seq_df["z_stat"].iloc[0]),
            "final_day_z": float(seq_df["z_stat"].iloc[-1]),
            "final_obf_boundary": float(seq_df["obf_boundary"].iloc[-1]),
        },
        "mde_curve": mde_df.to_dict(orient="records"),
        "decision": decision.to_dict(),
    }
    return summary, seq_df, mde_df


def _run_cuped_real_benchmark(
    orders_df: pd.DataFrame,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    """Real A/A CUPED benchmark using UCI Online Retail H1 (pre) vs H2 (post) customer spend."""
    split_date = pd.Timestamp("2011-06-01")
    h1 = (
        orders_df.loc[orders_df["invoice_date"] < split_date]
        .groupby("customer_id")["order_revenue"]
        .sum()
        .rename("pre_spend")
    )
    h2 = (
        orders_df.loc[orders_df["invoice_date"] >= split_date]
        .groupby("customer_id")["order_revenue"]
        .sum()
        .rename("post_spend")
    )
    # Repeat customers active in both H1 and H2
    cohort = pd.concat([h1, h2], axis=1, join="inner").dropna().reset_index()

    # Winsorize top 1% to reflect standard revenue metric capping in experimentation
    cap_pre = float(np.percentile(cohort["pre_spend"], 99))
    cap_post = float(np.percentile(cohort["post_spend"], 99))
    cohort["pre_spend"] = cohort["pre_spend"].clip(upper=cap_pre)
    cohort["post_spend"] = cohort["post_spend"].clip(upper=cap_post)

    # Random 50/50 A/A split with fixed seed
    rng = np.random.default_rng(RANDOM_SEED)
    assign = rng.integers(0, 2, size=len(cohort))
    grp_a = cohort.loc[assign == 0]
    grp_b = cohort.loc[assign == 1]

    cuped = run_cuped_ab_test(
        y_a=grp_a["post_spend"],
        x_a=grp_a["pre_spend"],
        y_b=grp_b["post_spend"],
        x_b=grp_b["pre_spend"],
        metric="h2_spend_aa_winsorized_99",
    )
    res_dict = cuped.to_dict()
    res_dict["split_date"] = "2011-06-01"
    res_dict["repeat_customers_n"] = int(len(cohort))
    res_dict["winsor_cap_pre_gbp"] = round(cap_pre, 2)
    res_dict["winsor_cap_post_gbp"] = round(cap_post, 2)
    return res_dict, cohort["pre_spend"].to_numpy(), cohort["post_spend"].to_numpy()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run E-Commerce Cohort & A/B Testing Pipeline")
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip downloading datasets if already present locally.",
    )
    args = parser.parse_args()

    ensure_directories()
    skip = args.skip_download

    print("[1/6] Downloading / verifying open datasets...")
    download_file(ONLINE_RETAIL_URL, ONLINE_RETAIL_RAW, skip_if_exists=True if skip else True)
    download_file(COOKIE_CATS_URL, COOKIE_CATS_RAW, skip_if_exists=True)
    download_file(ECOM_AB_URL, ECOM_AB_RAW, skip_if_exists=True)

    print("[2/6] Cleaning UCI Online Retail & building SQLite warehouse...")
    orders_df, retail_audit = load_and_clean_online_retail(ONLINE_RETAIL_RAW)
    build_sqlite_warehouse(orders_df, SQLITE_DB_PATH)

    print("[3/6] Executing SQL RFM, Cohort, Retention, ARPU & LTV queries...")
    rfm_df, rfm_summary = run_rfm_analysis(SQLITE_DB_PATH)
    cohort_df, retention_pivot, ltv_pivot, cohort_summary = run_cohort_analysis(SQLITE_DB_PATH)
    sql_funnel = run_sql_funnel_kpi(SQLITE_DB_PATH)
    pareto = compute_pareto_concentration(rfm_df["monetary"], top_pct=0.20)
    lifecycle_funnel = compute_funnel(
        [
            ("1+ Sipariş (Aktif)", sql_funnel["stage_1_plus_orders"]),
            ("2+ Sipariş (Tekrar)", sql_funnel["stage_2_plus_repeat"]),
            ("4+ Sipariş (Sadık)", sql_funnel["stage_4_plus_loyal"]),
            ("İlk %10 (VIP)", sql_funnel["stage_top_decile_vip"]),
        ]
    ).to_dict(orient="records")

    print("[4/6] Running Cookie Cats, E-Commerce AB & CUPED statistical suites...")
    cc_df, cc_audit = load_cookie_cats(COOKIE_CATS_RAW)
    cc_results = _run_cookie_cats_suite(cc_df, cc_audit)

    ecom_df, ecom_audit = load_ecom_ab_data(ECOM_AB_RAW)
    ecom_results, seq_df, mde_df = _run_ecom_ab_suite(ecom_df, ecom_audit)

    cuped_results, pre_spend, post_spend = _run_cuped_real_benchmark(orders_df)

    experiment_rows = [
        {
            "experiment": "Cookie Cats",
            "metric": "retention_1",
            "rate_control": cc_results["retention_1_ztest"]["rate_a"],
            "rate_treatment": cc_results["retention_1_ztest"]["rate_b"],
            "abs_lift": cc_results["retention_1_ztest"]["abs_lift"],
            "p_value": cc_results["retention_1_ztest"]["p_value"],
            "prob_b_beats_a": cc_results["retention_1_bayesian"]["prob_b_beats_a"],
            "srm_detected": cc_results["srm"]["srm_detected"],
            "decision": cc_results["decision"]["status"],
        },
        {
            "experiment": "Cookie Cats",
            "metric": "retention_7",
            "rate_control": cc_results["retention_7_ztest"]["rate_a"],
            "rate_treatment": cc_results["retention_7_ztest"]["rate_b"],
            "abs_lift": cc_results["retention_7_ztest"]["abs_lift"],
            "p_value": cc_results["retention_7_ztest"]["p_value"],
            "prob_b_beats_a": cc_results["retention_7_bayesian"]["prob_b_beats_a"],
            "srm_detected": cc_results["srm"]["srm_detected"],
            "decision": cc_results["decision"]["status"],
        },
        {
            "experiment": "E-Commerce Landing Page",
            "metric": "conversion_rate",
            "rate_control": ecom_results["conversion_ztest"]["rate_a"],
            "rate_treatment": ecom_results["conversion_ztest"]["rate_b"],
            "abs_lift": ecom_results["conversion_ztest"]["abs_lift"],
            "p_value": ecom_results["conversion_ztest"]["p_value"],
            "prob_b_beats_a": ecom_results["conversion_bayesian"]["prob_b_beats_a"],
            "srm_detected": ecom_results["srm_clean"]["srm_detected"],
            "decision": ecom_results["decision"]["status"],
        },
    ]
    export_bi_tables(rfm_df, rfm_summary, cohort_df, experiment_rows)

    print("[5/6] Generating 6 PNG charts & interactive HTML dashboard...")
    charts = [
        plot_cohort_retention_heatmap(retention_pivot),
        plot_cohort_cumulative_ltv(ltv_pivot, cohort_df),
        plot_rfm_segments_overview(rfm_summary),
        plot_cookie_cats_ab_decision(cc_results, cc_df),
        plot_ecom_ab_sequential_peeking(seq_df, mde_df, ecom_results),
        plot_cuped_variance_reduction(cuped_results, pre_spend, post_spend),
    ]

    results: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "online_retail": {
            "eda_audit": retail_audit,
            "sql_funnel_kpi": sql_funnel,
            "pareto": pareto,
            "lifecycle_funnel": lifecycle_funnel,
            "rfm_segments": rfm_summary.to_dict(orient="records"),
            "cohort_summary": cohort_summary,
        },
        "cookie_cats": cc_results,
        "ecom_ab": ecom_results,
        "cuped_benchmark": cuped_results,
        "artifacts": {
            "charts": [str(p.name) for p in charts],
            "sqlite_db": "data/processed/analytics.db",
            "bi_exports": [
                "data/processed/bi_exports/rfm_customers.csv",
                "data/processed/bi_exports/rfm_segments.csv",
                "data/processed/bi_exports/cohort_metrics.csv",
                "data/processed/bi_exports/ab_experiment_summary.csv",
            ],
        },
        "unmeasured": {
            "postgres_live_container": "ölçülmedi (Docker daemon kapalı)",
            "r_validation_execution": "ölçülmedi (Rscript sistemde kurulu değil)",
            "powerbi_desktop_pbix_screenshot": "ölçülmedi (Power BI Desktop GUI manuel dışa aktarım gerektirir)",
        },
    }

    ANALYSIS_RESULTS_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    build_interactive_dashboard(results)

    print("[6/6] Pipeline completed successfully.")
    print(f"  -> Results JSON : {ANALYSIS_RESULTS_PATH}")
    print(f"  -> Charts       : {len(charts)} PNGs in dashboards/assets/")
    print(f"  -> Retail       : {retail_audit['clean_orders']:,} orders | {retail_audit['unique_customers']:,} customers | £{retail_audit['total_net_revenue']:,.2f}")
    print(f"  -> Cookie Cats  : D7 lift={cc_results['retention_7_ztest']['abs_lift']*100:+.2f} pp (p={cc_results['retention_7_ztest']['p_value']:.4f}) -> {cc_results['decision']['status']}")
    print(f"  -> E-Com AB     : Conv lift={ecom_results['conversion_ztest']['abs_lift']*100:+.2f} pp (p={ecom_results['conversion_ztest']['p_value']:.4f}) -> {ecom_results['decision']['status']}")
    print(f"  -> CUPED (real) : Var reduction={cuped_results['variance_reduction_pct']:.2f}% | {cuped_results['effective_sample_multiplier']:.2f}x effective n")


if __name__ == "__main__":
    main()

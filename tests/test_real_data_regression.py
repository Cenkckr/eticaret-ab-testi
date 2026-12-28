"""Real-data regression tests validating pipeline invariants on downloaded open datasets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.ab_engine import (
    adjust_pvalues,
    audit_assignment_integrity,
    bayesian_beta_binomial,
    check_srm,
    continuous_welch_test,
    make_experiment_decision,
    mann_whitney_test,
    proportion_z_test,
    sequential_daily_trajectory,
)
from src.cohort_rfm import run_cohort_analysis, run_rfm_analysis, run_sql_funnel_kpi
from src.config import ANALYSIS_RESULTS_PATH, COOKIE_CATS_RAW, ECOM_AB_RAW, ONLINE_RETAIL_RAW
from src.data_loader import (
    build_sqlite_warehouse,
    load_and_clean_online_retail,
    load_cookie_cats,
    load_ecom_ab_data,
)
from src.funnel_metrics import compute_pareto_concentration
from src.run_pipeline import _run_cuped_real_benchmark


@pytest.mark.real_data
def test_online_retail_real_audit_and_sqlite_sql(tmp_path: Path) -> None:
    assert ONLINE_RETAIL_RAW.exists(), f"Missing dataset: {ONLINE_RETAIL_RAW}"

    orders_df, audit = load_and_clean_online_retail(ONLINE_RETAIL_RAW, use_cache=True)
    assert audit["raw_rows"] == 541909
    assert audit["cancelled_rows_removed"] == 9288
    assert audit["missing_customer_rows_removed"] == 134697
    assert audit["non_positive_qty_or_price_removed"] == 40
    assert audit["non_product_stockcode_removed"] == 1544
    assert audit["duplicate_rows_removed"] == 5187
    assert audit["clean_orders"] == 18402
    assert audit["unique_customers"] == 4334
    assert audit["total_net_revenue"] == pytest.approx(8737227.64, abs=0.05)

    db_path = tmp_path / "real_analytics.db"
    build_sqlite_warehouse(orders_df, db_path)

    rfm_df, rfm_summary = run_rfm_analysis(db_path)
    _, _, _, cohort_summary = run_cohort_analysis(db_path)
    sql_funnel = run_sql_funnel_kpi(db_path)
    pareto = compute_pareto_concentration(rfm_df["monetary"], top_pct=0.20)

    assert len(rfm_df) == 4334
    top_seg = rfm_summary.iloc[0]
    assert top_seg["segment"] == "Champions"
    assert int(top_seg["customers"]) == 991
    assert float(top_seg["revenue_share_pct"]) == pytest.approx(65.62, abs=0.05)

    assert cohort_summary["total_cohorts"] == 13
    assert cohort_summary["milestones"]["M0"]["weighted_retention_pct"] == 100.0
    assert cohort_summary["milestones"]["M1"]["weighted_retention_pct"] == pytest.approx(
        22.55, abs=0.05
    )

    assert sql_funnel["top_20pct_revenue_share_pct"] == pytest.approx(74.60, abs=0.05)
    assert pareto["gini"] == pytest.approx(0.7152, abs=0.001)


@pytest.mark.real_data
def test_cookie_cats_real_ab_and_multitest() -> None:
    assert COOKIE_CATS_RAW.exists(), f"Missing dataset: {COOKIE_CATS_RAW}"

    cc_df, cc_audit = load_cookie_cats(COOKIE_CATS_RAW)
    assert cc_audit["raw_rows"] == 90189
    assert cc_audit["sum_gamerounds_max"] == 49854
    assert cc_audit["outliers_above_p999"] == 91
    assert cc_audit["missing_values"] == 0
    assert cc_audit["duplicate_users"] == 0

    counts = {str(k): int(v) for k, v in cc_df["version"].value_counts().items()}
    srm = check_srm(counts, expected_ratios={"gate_30": 0.5, "gate_40": 0.5})
    assert not srm.srm_detected
    assert srm.p_value == pytest.approx(0.008608, abs=1e-4)

    g30 = cc_df.loc[cc_df["version"] == "gate_30"]
    g40 = cc_df.loc[cc_df["version"] == "gate_40"]

    d1 = proportion_z_test(
        int(g30["retention_1"].sum()),
        len(g30),
        int(g40["retention_1"].sum()),
        len(g40),
        metric="retention_1",
        control_label="gate_30",
        treatment_label="gate_40",
    )
    d7 = proportion_z_test(
        int(g30["retention_7"].sum()),
        len(g30),
        int(g40["retention_7"].sum()),
        len(g40),
        metric="retention_7",
        control_label="gate_30",
        treatment_label="gate_40",
    )
    d7_bayes = bayesian_beta_binomial(
        int(g30["retention_7"].sum()),
        len(g30),
        int(g40["retention_7"].sum()),
        len(g40),
        metric="retention_7",
    )

    assert d7.abs_lift == pytest.approx(-0.008201, abs=1e-5)
    assert d7.is_significant is True
    assert d7_bayes.prob_b_beats_a < 0.01

    p999 = float(cc_df["sum_gamerounds"].quantile(0.999))
    g30_trim = g30.loc[g30["sum_gamerounds"] <= p999, "sum_gamerounds"]
    g40_trim = g40.loc[g40["sum_gamerounds"] <= p999, "sum_gamerounds"]
    rounds_trim = continuous_welch_test(
        g30_trim, g40_trim, metric="sum_gamerounds_trimmed_p999"
    )
    rounds_mw = mann_whitney_test(
        g30["sum_gamerounds"], g40["sum_gamerounds"], metric="sum_gamerounds"
    )

    bh = adjust_pvalues(
        [d1.p_value, d7.p_value, rounds_mw["p_value"], rounds_trim.p_value],
        ["retention_1", "retention_7", "sum_gamerounds_mw", "sum_gamerounds_trimmed_welch"],
        method="fdr_bh",
    )
    d7_row = bh.loc[bh["metric"] == "retention_7"].iloc[0]
    assert bool(d7_row["reject_null"]) is True

    decision = make_experiment_decision(
        srm_result=srm,
        primary_result=d7,
        mde_practical=0.0,
        bayesian_result=d7_bayes,
    )
    assert decision.status == "DO_NOT_SHIP"


@pytest.mark.real_data
def test_ecom_ab_real_integrity_srm_and_sequential(tmp_path: Path) -> None:
    assert ECOM_AB_RAW.exists(), f"Missing dataset: {ECOM_AB_RAW}"

    ecom_df, ecom_audit = load_ecom_ab_data(
        ECOM_AB_RAW, clean_cache_path=tmp_path / "ecom_clean.csv"
    )
    assert ecom_audit["raw_rows"] == 294478
    assert ecom_audit["mismatch_rows_removed"] == 3893
    assert ecom_audit["duplicate_users_removed"] == 1
    assert ecom_audit["clean_unique_users"] == 290584

    integrity = audit_assignment_integrity(
        ecom_df,
        user_col="user_id",
        group_col="group",
        exposure_col="landing_page",
        expected_map={"control": "old_page", "treatment": "new_page"},
    )
    assert integrity["is_clean"] is True

    srm_clean = check_srm(
        ecom_audit["clean_group_counts"], expected_ratios={"control": 0.5, "treatment": 0.5}
    )
    assert not srm_clean.srm_detected
    assert srm_clean.p_value > 0.90

    ctrl = ecom_df.loc[ecom_df["group"] == "control", "converted"]
    trt = ecom_df.loc[ecom_df["group"] == "treatment", "converted"]
    conv_z = proportion_z_test(
        int(ctrl.sum()),
        len(ctrl),
        int(trt.sum()),
        len(trt),
        metric="conversion_rate",
        control_label="control (old_page)",
        treatment_label="treatment (new_page)",
    )
    assert conv_z.abs_lift == pytest.approx(-0.001578, abs=1e-5)
    assert conv_z.p_value == pytest.approx(0.1899, abs=1e-3)
    assert not conv_z.is_significant

    decision = make_experiment_decision(srm_result=srm_clean, primary_result=conv_z)
    assert decision.status == "DO_NOT_SHIP"

    seq_df = sequential_daily_trajectory(
        ecom_df,
        ts_col="timestamp",
        group_col="group",
        metric_col="converted",
        control_label="control",
        treatment_label="treatment",
    )
    assert len(seq_df) == 23
    assert int(seq_df["naive_peeking_cross"].sum()) == 0
    assert int(seq_df["obf_cross"].sum()) == 0


@pytest.mark.real_data
def test_cuped_real_online_retail_h1_h2_benchmark() -> None:
    assert ONLINE_RETAIL_RAW.exists(), f"Missing dataset: {ONLINE_RETAIL_RAW}"

    orders_df, _ = load_and_clean_online_retail(ONLINE_RETAIL_RAW, use_cache=True)
    res, _, _ = _run_cuped_real_benchmark(orders_df)

    assert res["repeat_customers_n"] == 1923
    assert res["corr_xy"] == pytest.approx(0.82658, abs=1e-4)
    assert res["variance_reduction_pct"] == pytest.approx(68.27, abs=0.1)
    assert res["effective_sample_multiplier"] == pytest.approx(3.152, abs=0.01)
    assert not res["raw_test"]["is_significant"]
    assert not res["cuped_test"]["is_significant"]


@pytest.mark.real_data
def test_analysis_results_json_integrity() -> None:
    assert ANALYSIS_RESULTS_PATH.exists(), f"Missing file: {ANALYSIS_RESULTS_PATH}"
    data = json.loads(ANALYSIS_RESULTS_PATH.read_text(encoding="utf-8"))

    assert data["online_retail"]["eda_audit"]["clean_orders"] == 18402
    assert data["cookie_cats"]["decision"]["status"] == "DO_NOT_SHIP"
    assert data["ecom_ab"]["decision"]["status"] == "DO_NOT_SHIP"
    assert data["cuped_benchmark"]["variance_reduction_pct"] == pytest.approx(68.27, abs=0.1)

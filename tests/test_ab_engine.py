"""Unit tests for src/ab_engine.py."""

from __future__ import annotations

import numpy as np
import pytest

from src.ab_engine import (
    adjust_pvalues,
    apply_cuped,
    bayesian_beta_binomial,
    bootstrap_diff_ci,
    check_srm,
    continuous_welch_test,
    make_experiment_decision,
    mann_whitney_test,
    obrien_fleming_boundaries,
    power_analysis_continuous,
    power_analysis_proportion,
    proportion_z_test,
    run_cuped_ab_test,
)


def test_power_analysis_proportion_monotonicity() -> None:
    small_mde = power_analysis_proportion(0.10, 0.05, alpha=0.05, power=0.80)
    large_mde = power_analysis_proportion(0.10, 0.15, alpha=0.05, power=0.80)
    assert small_mde["n_per_control"] > large_mde["n_per_control"]

    high_power = power_analysis_proportion(0.10, 0.10, alpha=0.05, power=0.90)
    base_power = power_analysis_proportion(0.10, 0.10, alpha=0.05, power=0.80)
    assert high_power["n_per_control"] > base_power["n_per_control"]
    # Textbook two-sided check: p1=0.10, p2=0.11, alpha=0.05, power=0.80 -> ~14,750 per variant
    assert 13500 <= base_power["n_per_control"] <= 16000


def test_power_analysis_continuous_sanity() -> None:
    res = power_analysis_continuous(mean=100.0, std=50.0, mde_relative=0.10, alpha=0.05, power=0.80)
    assert res["cohens_d"] == pytest.approx(0.2, abs=1e-4)
    assert 380 <= res["n_per_control"] <= 410


def test_srm_check_balanced_and_skewed() -> None:
    ok = check_srm({"control": 5020, "treatment": 4980})
    assert not ok.srm_detected
    assert ok.p_value > 0.05

    bad = check_srm({"control": 5500, "treatment": 4500})
    assert bad.srm_detected
    assert bad.p_value < 0.001


def test_proportion_z_test_recovery() -> None:
    res = proportion_z_test(conv_a=1000, n_a=10000, conv_b=1150, n_b=10000)
    assert res.rate_a == pytest.approx(0.10, abs=1e-6)
    assert res.rate_b == pytest.approx(0.115, abs=1e-6)
    assert res.abs_lift == pytest.approx(0.015, abs=1e-6)
    assert res.is_significant
    assert res.ci_low > 0 and res.ci_high > res.ci_low
    assert res.ci_newcombe_low > 0 and res.ci_newcombe_high > res.ci_newcombe_low


def test_welch_and_mann_whitney_and_bootstrap() -> None:
    rng = np.random.default_rng(7)
    a = rng.normal(10.0, 2.0, size=500)
    b = rng.normal(10.8, 2.5, size=500)

    w = continuous_welch_test(a, b)
    assert w.is_significant
    assert w.abs_diff > 0.4

    mw = mann_whitney_test(a, b)
    assert mw["is_significant"]
    assert mw["rank_biserial"] > 0

    boot1 = bootstrap_diff_ci(a, b, n_boot=1000, seed=123)
    boot2 = bootstrap_diff_ci(a, b, n_boot=1000, seed=123)
    assert boot1["ci_low"] == boot2["ci_low"]
    assert boot1["ci_high"] == boot2["ci_high"]
    assert boot1["ci_low"] > 0


def test_bayesian_beta_binomial() -> None:
    clear_win = bayesian_beta_binomial(100, 1000, 160, 1000, n_draws=30000, seed=42)
    assert clear_win.prob_b_beats_a > 0.99
    assert clear_win.expected_loss_choosing_b < 0.001

    tie = bayesian_beta_binomial(500, 5000, 500, 5000, n_draws=30000, seed=42)
    assert 0.45 <= tie.prob_b_beats_a <= 0.55


def test_cuped_variance_reduction_correlated_and_uncorrelated() -> None:
    rng = np.random.default_rng(42)
    x = rng.normal(50.0, 10.0, size=4000)
    y_corr = 0.8 * x + rng.normal(0.0, 6.0, size=4000)
    y_uncorr = rng.normal(50.0, 10.0, size=4000)

    _, info_corr = apply_cuped(y_corr, x)
    assert info_corr["variance_reduction_pct"] > 50.0
    assert info_corr["effective_sample_multiplier"] > 2.0

    _, info_uncorr = apply_cuped(y_uncorr, x)
    assert -1.0 <= info_uncorr["variance_reduction_pct"] <= 3.0

    res = run_cuped_ab_test(y_corr[:2000], x[:2000], y_corr[2000:] + 1.5, x[2000:])
    assert res.se_reduction_pct > 25.0
    assert res.ci_width_reduction_pct > 25.0


def test_obrien_fleming_boundaries_decreasing() -> None:
    df = obrien_fleming_boundaries(n_looks=10, alpha=0.05)
    assert len(df) == 10
    assert df["z_boundary"].is_monotonic_decreasing
    assert df["z_boundary"].iloc[-1] == pytest.approx(1.96, abs=0.01)


def test_multiple_testing_ordering() -> None:
    p_vals = [0.001, 0.02, 0.04, 0.25]
    labels = ["m1", "m2", "m3", "m4"]
    bonf = adjust_pvalues(p_vals, labels, method="bonferroni")
    holm = adjust_pvalues(p_vals, labels, method="holm")
    bh = adjust_pvalues(p_vals, labels, method="fdr_bh")

    for i in range(len(p_vals)):
        assert bonf.loc[i, "adjusted_p_value"] >= holm.loc[i, "adjusted_p_value"] - 1e-12
        assert holm.loc[i, "adjusted_p_value"] >= bh.loc[i, "adjusted_p_value"] - 1e-12
        assert bh.loc[i, "adjusted_p_value"] >= p_vals[i] - 1e-12


def test_decision_matrix_rules() -> None:
    srm_fail = check_srm({"a": 6000, "b": 4000})
    sig_pos = proportion_z_test(100, 1000, 150, 1000)
    assert make_experiment_decision(srm_fail, sig_pos).status == "BLOCKED_SRM"

    srm_ok = check_srm({"a": 5000, "b": 5000})
    assert make_experiment_decision(srm_ok, sig_pos, mde_practical=0.01).status == "SHIP"

    sig_neg = proportion_z_test(150, 1000, 100, 1000)
    assert make_experiment_decision(srm_ok, sig_neg).status == "DO_NOT_SHIP"

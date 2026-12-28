"""Unit tests for src/funnel_metrics.py."""

from __future__ import annotations

import numpy as np
import pytest

from src.funnel_metrics import compute_funnel, compute_pareto_concentration


def test_compute_funnel_arithmetic() -> None:
    df = compute_funnel([("Visit", 1000), ("Cart", 400), ("Checkout", 200), ("Purchase", 100)])
    assert list(df["step_conversion_pct"]) == [100.0, 40.0, 50.0, 50.0]
    assert list(df["step_dropoff_pct"]) == [0.0, 60.0, 50.0, 50.0]
    assert list(df["cumulative_conversion_pct"]) == [100.0, 40.0, 20.0, 10.0]
    assert df["cumulative_conversion_pct"].is_monotonic_decreasing


def test_compute_funnel_empty_and_zero() -> None:
    assert compute_funnel([]).empty
    df = compute_funnel([("Visit", 0), ("Cart", 0)])
    assert list(df["cumulative_conversion_pct"]) == [0.0, 0.0]


def test_pareto_concentration_equal_and_skewed() -> None:
    equal = compute_pareto_concentration(np.full(100, 50.0), top_pct=0.20)
    assert equal["top_share_pct"] == pytest.approx(20.0, abs=0.1)
    assert equal["gini"] == pytest.approx(0.0, abs=1e-4)

    skewed_arr = np.concatenate([np.full(80, 10.0), np.full(20, 400.0)])
    skewed = compute_pareto_concentration(skewed_arr, top_pct=0.20)
    assert skewed["top_share_pct"] > 90.0
    assert skewed["gini"] > 0.6

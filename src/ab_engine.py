"""Modular A/B Testing Statistical Engine.

Includes:
- Power & sample size planning (proportion & continuous) + MDE curve
- Sample Ratio Mismatch (SRM) & assignment integrity guardrails
- Frequentist tests (Proportion Z-test with Wald & Newcombe-Wilson CIs, Welch t-test)
- Non-parametric & resampling tests (Mann-Whitney U, Bootstrap CI)
- Bayesian Beta-Binomial inference (P(B>A), Expected Loss, 95% CrI, ROPE)
- CUPED variance reduction (Deng et al. 2013 pooled-theta estimator)
- Sequential testing (O'Brien-Fleming interim boundaries & peeking audit)
- Multiple testing corrections (Bonferroni, Holm, Benjamini-Hochberg FDR)
- Automated Ship / Do-Not-Ship / Iterate / Blocked-SRM Decision Matrix
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower, TTestIndPower
from statsmodels.stats.proportion import proportion_effectsize

from src.config import (
    BAYESIAN_DRAWS,
    BOOTSTRAP_ITERATIONS,
    DEFAULT_ALPHA,
    DEFAULT_POWER,
    DEFAULT_ROPE,
    RANDOM_SEED,
    SRM_ALPHA,
)


@dataclass
class SRMResult:
    observed_counts: dict[str, int]
    expected_counts: dict[str, float]
    observed_ratios: dict[str, float]
    expected_ratios: dict[str, float]
    chi2_stat: float
    p_value: float
    alpha: float
    srm_detected: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProportionTestResult:
    metric: str
    control_label: str
    treatment_label: str
    n_a: int
    n_b: int
    conv_a: int
    conv_b: int
    rate_a: float
    rate_b: float
    abs_lift: float
    rel_lift: float
    z_stat: float
    p_value: float
    ci_low: float
    ci_high: float
    ci_newcombe_low: float
    ci_newcombe_high: float
    alpha: float
    is_significant: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ContinuousTestResult:
    metric: str
    n_a: int
    n_b: int
    mean_a: float
    mean_b: float
    std_a: float
    std_b: float
    abs_diff: float
    rel_lift: float
    t_stat: float
    df: float
    p_value: float
    ci_low: float
    ci_high: float
    cohens_d: float
    alpha: float
    is_significant: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BayesianResult:
    metric: str
    prob_b_beats_a: float
    expected_loss_choosing_b: float
    expected_loss_choosing_a: float
    posterior_mean_diff: float
    credible_low: float
    credible_high: float
    rope: float
    prob_in_rope: float
    n_draws: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CUPEDResult:
    metric: str
    theta: float
    corr_xy: float
    raw_var_a: float
    raw_var_b: float
    cuped_var_a: float
    cuped_var_b: float
    variance_reduction_pct: float
    se_reduction_pct: float
    ci_width_reduction_pct: float
    effective_sample_multiplier: float
    raw_test: ContinuousTestResult
    cuped_test: ContinuousTestResult

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DecisionReport:
    status: str  # BLOCKED_SRM | SHIP | DO_NOT_SHIP | ITERATE_EXTEND
    primary_metric: str
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _wilson_ci(successes: int, n: int, z: float) -> tuple[float, float]:
    """Wilson score confidence interval for a single proportion."""
    if n == 0:
        return 0.0, 0.0
    p = successes / n
    denom = 1.0 + (z**2) / n
    center = (p + (z**2) / (2.0 * n)) / denom
    half = z * np.sqrt((p * (1.0 - p) + (z**2) / (4.0 * n)) / n) / denom
    return float(max(0.0, center - half)), float(min(1.0, center + half))


def power_analysis_proportion(
    baseline_rate: float,
    mde_relative: float,
    alpha: float = DEFAULT_ALPHA,
    power: float = DEFAULT_POWER,
    ratio: float = 1.0,
) -> dict[str, Any]:
    """Compute required sample size per variant and estimated runtime table."""
    if not (0 < baseline_rate < 1):
        raise ValueError("baseline_rate must be strictly between 0 and 1.")
    if mde_relative == 0:
        raise ValueError("mde_relative must be non-zero.")

    target_rate = baseline_rate * (1.0 + mde_relative)
    if not (0 < target_rate < 1):
        raise ValueError(f"target_rate ({target_rate:.4f}) must be between 0 and 1.")

    effect_size = proportion_effectsize(target_rate, baseline_rate)
    analysis = NormalIndPower()
    n_control = int(
        np.ceil(
            analysis.solve_power(
                effect_size=abs(effect_size),
                power=power,
                alpha=alpha,
                ratio=ratio,
                alternative="two-sided",
            )
        )
    )
    n_treatment = int(np.ceil(n_control * ratio))
    n_total = n_control + n_treatment

    runtime_days = {
        str(traffic): int(np.ceil(n_total / traffic))
        for traffic in (1000, 5000, 10000, 25000)
    }
    return {
        "baseline_rate": round(float(baseline_rate), 6),
        "target_rate": round(float(target_rate), 6),
        "mde_relative": round(float(mde_relative), 4),
        "mde_absolute": round(float(target_rate - baseline_rate), 6),
        "cohens_h": round(float(abs(effect_size)), 6),
        "alpha": alpha,
        "power": power,
        "ratio": ratio,
        "n_per_control": n_control,
        "n_per_treatment": n_treatment,
        "n_total": n_total,
        "estimated_days_by_daily_traffic": runtime_days,
    }


def power_analysis_continuous(
    mean: float,
    std: float,
    mde_relative: float,
    alpha: float = DEFAULT_ALPHA,
    power: float = DEFAULT_POWER,
    ratio: float = 1.0,
) -> dict[str, Any]:
    """Compute required sample size per variant for a continuous metric."""
    if std <= 0:
        raise ValueError("std must be positive.")
    abs_mde = abs(mean * mde_relative)
    cohens_d = abs_mde / std
    analysis = TTestIndPower()
    n_control = int(
        np.ceil(
            analysis.solve_power(
                effect_size=cohens_d,
                power=power,
                alpha=alpha,
                ratio=ratio,
                alternative="two-sided",
            )
        )
    )
    n_treatment = int(np.ceil(n_control * ratio))
    return {
        "mean": round(float(mean), 4),
        "std": round(float(std), 4),
        "mde_relative": round(float(mde_relative), 4),
        "mde_absolute": round(float(abs_mde), 4),
        "cohens_d": round(float(cohens_d), 6),
        "alpha": alpha,
        "power": power,
        "n_per_control": n_control,
        "n_per_treatment": n_treatment,
        "n_total": n_control + n_treatment,
    }


def mde_curve(
    baseline_rate: float,
    sample_sizes: list[int],
    alpha: float = DEFAULT_ALPHA,
    power: float = DEFAULT_POWER,
) -> pd.DataFrame:
    """Compute minimum detectable absolute and relative lift for each per-variant sample size."""
    analysis = NormalIndPower()
    rows: list[dict[str, float]] = []
    for n in sample_sizes:
        h = float(
            analysis.solve_power(
                nobs1=n,
                effect_size=None,
                power=power,
                alpha=alpha,
                ratio=1.0,
                alternative="two-sided",
            )
        )
        # Invert Cohen's h: p2 = sin(h/2 + arcsin(sqrt(p1)))^2
        theta1 = np.arcsin(np.sqrt(baseline_rate))
        p2 = float(np.sin(min(np.pi / 2, theta1 + h / 2.0)) ** 2)
        abs_mde = p2 - baseline_rate
        rel_mde = abs_mde / baseline_rate
        rows.append(
            {
                "n_per_variant": int(n),
                "n_total": int(2 * n),
                "mde_absolute": round(abs_mde, 6),
                "mde_relative_pct": round(rel_mde * 100.0, 3),
            }
        )
    return pd.DataFrame(rows)


def check_srm(
    observed_counts: dict[str, int],
    expected_ratios: dict[str, float] | None = None,
    alpha: float = SRM_ALPHA,
) -> SRMResult:
    """Chi-square goodness-of-fit test for Sample Ratio Mismatch (SRM)."""
    keys = list(observed_counts.keys())
    obs = np.array([observed_counts[k] for k in keys], dtype=float)
    total = float(obs.sum())
    if total <= 0:
        raise ValueError("Total observed count must be positive.")

    if expected_ratios is None:
        exp_ratios_arr = np.full(len(keys), 1.0 / len(keys))
    else:
        raw_r = np.array([expected_ratios[k] for k in keys], dtype=float)
        exp_ratios_arr = raw_r / raw_r.sum()

    exp = total * exp_ratios_arr
    chi2_stat, p_val = stats.chisquare(f_obs=obs, f_exp=exp)

    return SRMResult(
        observed_counts={k: int(v) for k, v in zip(keys, obs)},
        expected_counts={k: round(float(v), 2) for k, v in zip(keys, exp)},
        observed_ratios={k: round(float(v / total), 5) for k, v in zip(keys, obs)},
        expected_ratios={k: round(float(r), 5) for k, r in zip(keys, exp_ratios_arr)},
        chi2_stat=round(float(chi2_stat), 4),
        p_value=float(p_val),
        alpha=alpha,
        srm_detected=bool(p_val < alpha),
    )


def audit_assignment_integrity(
    df: pd.DataFrame,
    user_col: str,
    group_col: str,
    exposure_col: str | None = None,
    expected_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Audit duplicate user assignments and optional group-vs-exposure mismatches."""
    duplicate_users = int(df[user_col].duplicated().sum())
    mismatches = 0
    if exposure_col and expected_map:
        expected_series = df[group_col].map(expected_map)
        mismatches = int((df[exposure_col] != expected_series).sum())
    return {
        "rows": int(len(df)),
        "unique_users": int(df[user_col].nunique()),
        "duplicate_users": duplicate_users,
        "assignment_mismatches": mismatches,
        "is_clean": duplicate_users == 0 and mismatches == 0,
    }


def proportion_z_test(
    conv_a: int,
    n_a: int,
    conv_b: int,
    n_b: int,
    alpha: float = DEFAULT_ALPHA,
    metric: str = "conversion_rate",
    control_label: str = "control",
    treatment_label: str = "treatment",
) -> ProportionTestResult:
    """Two-sided pooled Z-test for two independent proportions with Wald and Newcombe-Wilson CIs."""
    p_a = conv_a / n_a
    p_b = conv_b / n_b
    abs_lift = p_b - p_a
    rel_lift = (abs_lift / p_a) if p_a > 0 else float("nan")

    p_pool = (conv_a + conv_b) / (n_a + n_b)
    se_pool = float(np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_a + 1.0 / n_b)))
    z_stat = (abs_lift / se_pool) if se_pool > 0 else 0.0
    p_value = float(2.0 * stats.norm.sf(abs(z_stat)))

    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))
    se_unpooled = float(np.sqrt(p_a * (1.0 - p_a) / n_a + p_b * (1.0 - p_b) / n_b))
    ci_low = abs_lift - z_crit * se_unpooled
    ci_high = abs_lift + z_crit * se_unpooled

    # Newcombe-Wilson hybrid CI for difference in proportions
    l_a, u_a = _wilson_ci(conv_a, n_a, z_crit)
    l_b, u_b = _wilson_ci(conv_b, n_b, z_crit)
    nw_low = abs_lift - np.sqrt((p_a - u_a) ** 2 + (p_b - l_b) ** 2)
    nw_high = abs_lift + np.sqrt((p_a - l_a) ** 2 + (p_b - u_b) ** 2)

    return ProportionTestResult(
        metric=metric,
        control_label=control_label,
        treatment_label=treatment_label,
        n_a=int(n_a),
        n_b=int(n_b),
        conv_a=int(conv_a),
        conv_b=int(conv_b),
        rate_a=round(float(p_a), 6),
        rate_b=round(float(p_b), 6),
        abs_lift=round(float(abs_lift), 6),
        rel_lift=round(float(rel_lift), 6),
        z_stat=round(float(z_stat), 4),
        p_value=float(p_value),
        ci_low=round(float(ci_low), 6),
        ci_high=round(float(ci_high), 6),
        ci_newcombe_low=round(float(nw_low), 6),
        ci_newcombe_high=round(float(nw_high), 6),
        alpha=alpha,
        is_significant=bool(p_value < alpha),
    )


def continuous_welch_test(
    a: np.ndarray | pd.Series,
    b: np.ndarray | pd.Series,
    alpha: float = DEFAULT_ALPHA,
    metric: str = "continuous_metric",
) -> ContinuousTestResult:
    """Two-sided Welch's unequal-variance t-test with CI and Cohen's d."""
    arr_a = np.asarray(a, dtype=float)
    arr_b = np.asarray(b, dtype=float)
    n_a, n_b = len(arr_a), len(arr_b)
    mean_a, mean_b = float(arr_a.mean()), float(arr_b.mean())
    var_a, var_b = float(arr_a.var(ddof=1)), float(arr_b.var(ddof=1))
    std_a, std_b = float(np.sqrt(var_a)), float(np.sqrt(var_b))

    abs_diff = mean_b - mean_a
    rel_lift = (abs_diff / mean_a) if mean_a != 0 else float("nan")

    se = float(np.sqrt(var_a / n_a + var_b / n_b))
    t_stat = (abs_diff / se) if se > 0 else 0.0

    # Welch-Satterthwaite degrees of freedom
    num = (var_a / n_a + var_b / n_b) ** 2
    den = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    df = float(num / den) if den > 0 else float(n_a + n_b - 2)
    p_value = float(2.0 * stats.t.sf(abs(t_stat), df))

    t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df))
    ci_low = abs_diff - t_crit * se
    ci_high = abs_diff + t_crit * se

    pooled_std = float(np.sqrt(((n_a - 1) * var_a + (n_b - 1) * var_b) / (n_a + n_b - 2)))
    cohens_d = (abs_diff / pooled_std) if pooled_std > 0 else 0.0

    return ContinuousTestResult(
        metric=metric,
        n_a=int(n_a),
        n_b=int(n_b),
        mean_a=round(mean_a, 4),
        mean_b=round(mean_b, 4),
        std_a=round(std_a, 4),
        std_b=round(std_b, 4),
        abs_diff=round(abs_diff, 4),
        rel_lift=round(float(rel_lift), 6),
        t_stat=round(t_stat, 4),
        df=round(df, 2),
        p_value=float(p_value),
        ci_low=round(ci_low, 4),
        ci_high=round(ci_high, 4),
        cohens_d=round(cohens_d, 6),
        alpha=alpha,
        is_significant=bool(p_value < alpha),
    )


def mann_whitney_test(
    a: np.ndarray | pd.Series,
    b: np.ndarray | pd.Series,
    alpha: float = DEFAULT_ALPHA,
    metric: str = "continuous_metric",
) -> dict[str, Any]:
    """Two-sided Mann-Whitney U non-parametric test with rank-biserial correlation."""
    arr_a = np.asarray(a, dtype=float)
    arr_b = np.asarray(b, dtype=float)
    u_stat, p_val = stats.mannwhitneyu(arr_b, arr_a, alternative="two-sided")
    n_a, n_b = len(arr_a), len(arr_b)
    rank_biserial = float(2.0 * u_stat / (n_a * n_b) - 1.0)
    return {
        "metric": metric,
        "n_a": int(n_a),
        "n_b": int(n_b),
        "median_a": round(float(np.median(arr_a)), 4),
        "median_b": round(float(np.median(arr_b)), 4),
        "u_stat": round(float(u_stat), 2),
        "p_value": float(p_val),
        "rank_biserial": round(rank_biserial, 6),
        "alpha": alpha,
        "is_significant": bool(p_val < alpha),
    }


def bootstrap_diff_ci(
    a: np.ndarray | pd.Series,
    b: np.ndarray | pd.Series,
    stat_fn: Callable[[np.ndarray], float] = np.mean,
    n_boot: int = BOOTSTRAP_ITERATIONS,
    alpha: float = DEFAULT_ALPHA,
    seed: int = RANDOM_SEED,
    metric: str = "bootstrap_diff",
) -> dict[str, Any]:
    """Vectorized percentile bootstrap confidence interval for stat(B) - stat(A)."""
    arr_a = np.asarray(a, dtype=float)
    arr_b = np.asarray(b, dtype=float)
    rng = np.random.default_rng(seed)

    obs_diff = float(stat_fn(arr_b) - stat_fn(arr_a))
    diffs = np.empty(n_boot, dtype=float)

    if stat_fn is np.mean:
        # Fast chunked vectorized bootstrap for mean difference
        chunk = 250
        for start in range(0, n_boot, chunk):
            size = min(chunk, n_boot - start)
            idx_a = rng.integers(0, len(arr_a), size=(size, len(arr_a)))
            idx_b = rng.integers(0, len(arr_b), size=(size, len(arr_b)))
            diffs[start : start + size] = arr_b[idx_b].mean(axis=1) - arr_a[idx_a].mean(axis=1)
    else:
        for i in range(n_boot):
            sa = rng.choice(arr_a, size=len(arr_a), replace=True)
            sb = rng.choice(arr_b, size=len(arr_b), replace=True)
            diffs[i] = float(stat_fn(sb) - stat_fn(sa))

    ci_low, ci_high = np.percentile(diffs, [100 * (alpha / 2.0), 100 * (1.0 - alpha / 2.0)])
    # Two-sided bootstrap p-value relative to zero
    p_pos = float(np.mean(diffs >= 0.0))
    p_neg = float(np.mean(diffs <= 0.0))
    p_val = float(min(1.0, 2.0 * min(p_pos, p_neg)))

    return {
        "metric": metric,
        "observed_diff": round(obs_diff, 4),
        "ci_low": round(float(ci_low), 4),
        "ci_high": round(float(ci_high), 4),
        "bootstrap_p_value": p_val,
        "n_boot": int(n_boot),
        "seed": int(seed),
    }


def bayesian_beta_binomial(
    conv_a: int,
    n_a: int,
    conv_b: int,
    n_b: int,
    prior_alpha: float = 1.0,
    prior_beta: float = 1.0,
    rope: float = DEFAULT_ROPE,
    n_draws: int = BAYESIAN_DRAWS,
    seed: int = RANDOM_SEED,
    metric: str = "conversion_rate",
) -> BayesianResult:
    """Conjugate Beta-Binomial Bayesian A/B test with Expected Loss and ROPE."""
    rng = np.random.default_rng(seed)
    draws_a = rng.beta(prior_alpha + conv_a, prior_beta + (n_a - conv_a), size=n_draws)
    draws_b = rng.beta(prior_alpha + conv_b, prior_beta + (n_b - conv_b), size=n_draws)
    diff = draws_b - draws_a

    prob_b_beats_a = float(np.mean(draws_b > draws_a))
    expected_loss_b = float(np.mean(np.maximum(draws_a - draws_b, 0.0)))
    expected_loss_a = float(np.mean(np.maximum(draws_b - draws_a, 0.0)))
    cr_low, cr_high = np.percentile(diff, [2.5, 97.5])
    prob_in_rope = float(np.mean(np.abs(diff) <= rope))

    return BayesianResult(
        metric=metric,
        prob_b_beats_a=round(prob_b_beats_a, 5),
        expected_loss_choosing_b=round(expected_loss_b, 6),
        expected_loss_choosing_a=round(expected_loss_a, 6),
        posterior_mean_diff=round(float(diff.mean()), 6),
        credible_low=round(float(cr_low), 6),
        credible_high=round(float(cr_high), 6),
        rope=rope,
        prob_in_rope=round(prob_in_rope, 5),
        n_draws=int(n_draws),
    )


def apply_cuped(
    y: np.ndarray | pd.Series,
    x: np.ndarray | pd.Series,
) -> tuple[np.ndarray, dict[str, float]]:
    """Apply CUPED adjustment Y_cuped = Y - theta * (X - E[X]) using a pre-experiment covariate."""
    arr_y = np.asarray(y, dtype=float)
    arr_x = np.asarray(x, dtype=float)
    var_x = float(arr_x.var(ddof=1))
    var_y = float(arr_y.var(ddof=1))
    if var_x <= 0:
        return arr_y.copy(), {
            "theta": 0.0,
            "corr_xy": 0.0,
            "raw_var": var_y,
            "cuped_var": var_y,
            "variance_reduction_pct": 0.0,
            "effective_sample_multiplier": 1.0,
        }

    cov_xy = float(np.cov(arr_y, arr_x, ddof=1)[0, 1])
    theta = cov_xy / var_x
    y_cuped = arr_y - theta * (arr_x - float(arr_x.mean()))
    cuped_var = float(y_cuped.var(ddof=1))
    corr_xy = float(np.corrcoef(arr_y, arr_x)[0, 1])
    var_reduction = (1.0 - cuped_var / var_y) * 100.0 if var_y > 0 else 0.0
    multiplier = (var_y / cuped_var) if cuped_var > 0 else 1.0

    return y_cuped, {
        "theta": round(theta, 6),
        "corr_xy": round(corr_xy, 5),
        "raw_var": round(var_y, 2),
        "cuped_var": round(cuped_var, 2),
        "variance_reduction_pct": round(var_reduction, 2),
        "effective_sample_multiplier": round(multiplier, 3),
    }


def run_cuped_ab_test(
    y_a: np.ndarray | pd.Series,
    x_a: np.ndarray | pd.Series,
    y_b: np.ndarray | pd.Series,
    x_b: np.ndarray | pd.Series,
    alpha: float = DEFAULT_ALPHA,
    metric: str = "cuped_revenue",
) -> CUPEDResult:
    """Run Welch A/B test on raw and pooled-theta CUPED metrics (Deng et al. 2013)."""
    ya = np.asarray(y_a, dtype=float)
    xa = np.asarray(x_a, dtype=float)
    yb = np.asarray(y_b, dtype=float)
    xb = np.asarray(x_b, dtype=float)

    raw_test = continuous_welch_test(ya, yb, alpha=alpha, metric=f"{metric}_raw")

    # Fit theta on POOLED data (independent of treatment assignment) to avoid bias
    x_pool = np.concatenate([xa, xb])
    y_pool = np.concatenate([ya, yb])
    var_x = float(x_pool.var(ddof=1))
    cov_xy = float(np.cov(y_pool, x_pool, ddof=1)[0, 1])
    theta = (cov_xy / var_x) if var_x > 0 else 0.0
    x_mean = float(x_pool.mean())
    corr_xy = float(np.corrcoef(y_pool, x_pool)[0, 1]) if var_x > 0 else 0.0

    ya_cuped = ya - theta * (xa - x_mean)
    yb_cuped = yb - theta * (xb - x_mean)
    cuped_test = continuous_welch_test(ya_cuped, yb_cuped, alpha=alpha, metric=f"{metric}_cuped")

    raw_var_avg = (float(ya.var(ddof=1)) + float(yb.var(ddof=1))) / 2.0
    cuped_var_avg = (float(ya_cuped.var(ddof=1)) + float(yb_cuped.var(ddof=1))) / 2.0
    var_red_pct = (1.0 - cuped_var_avg / raw_var_avg) * 100.0 if raw_var_avg > 0 else 0.0

    raw_ci_width = raw_test.ci_high - raw_test.ci_low
    cuped_ci_width = cuped_test.ci_high - cuped_test.ci_low
    ci_red_pct = (1.0 - cuped_ci_width / raw_ci_width) * 100.0 if raw_ci_width > 0 else 0.0

    raw_se = float(np.sqrt(ya.var(ddof=1) / len(ya) + yb.var(ddof=1) / len(yb)))
    cuped_se = float(np.sqrt(ya_cuped.var(ddof=1) / len(ya) + yb_cuped.var(ddof=1) / len(yb)))
    se_red_pct = (1.0 - cuped_se / raw_se) * 100.0 if raw_se > 0 else 0.0

    multiplier = (raw_var_avg / cuped_var_avg) if cuped_var_avg > 0 else 1.0

    return CUPEDResult(
        metric=metric,
        theta=round(theta, 6),
        corr_xy=round(corr_xy, 5),
        raw_var_a=round(float(ya.var(ddof=1)), 2),
        raw_var_b=round(float(yb.var(ddof=1)), 2),
        cuped_var_a=round(float(ya_cuped.var(ddof=1)), 2),
        cuped_var_b=round(float(yb_cuped.var(ddof=1)), 2),
        variance_reduction_pct=round(var_red_pct, 2),
        se_reduction_pct=round(se_red_pct, 2),
        ci_width_reduction_pct=round(ci_red_pct, 2),
        effective_sample_multiplier=round(multiplier, 3),
        raw_test=raw_test,
        cuped_test=cuped_test,
    )


def obrien_fleming_boundaries(n_looks: int, alpha: float = DEFAULT_ALPHA) -> pd.DataFrame:
    """Approximate O'Brien-Fleming alpha-spending z-boundaries across equally spaced looks."""
    if n_looks < 1:
        raise ValueError("n_looks must be >= 1.")
    z_final = float(stats.norm.ppf(1.0 - alpha / 2.0))
    rows: list[dict[str, float | int]] = []
    for k in range(1, n_looks + 1):
        info_frac = k / n_looks
        z_bound = z_final / float(np.sqrt(info_frac))
        nominal_alpha = float(2.0 * stats.norm.sf(z_bound))
        rows.append(
            {
                "look": k,
                "information_fraction": round(info_frac, 4),
                "z_boundary": round(z_bound, 4),
                "nominal_alpha": round(nominal_alpha, 6),
            }
        )
    return pd.DataFrame(rows)


def sequential_daily_trajectory(
    df: pd.DataFrame,
    ts_col: str,
    group_col: str,
    metric_col: str,
    control_label: str,
    treatment_label: str,
    alpha: float = DEFAULT_ALPHA,
) -> pd.DataFrame:
    """Compute daily cumulative Z-stat vs O'Brien-Fleming boundary to audit peeking risk."""
    work = df.copy()
    work["_date"] = pd.to_datetime(work[ts_col]).dt.floor("D")
    daily_dates = sorted(work["_date"].unique())
    boundaries = obrien_fleming_boundaries(len(daily_dates), alpha=alpha)
    z_final = float(stats.norm.ppf(1.0 - alpha / 2.0))

    rows: list[dict[str, Any]] = []
    for idx, dt in enumerate(daily_dates):
        sub = work.loc[work["_date"] <= dt]
        grp_a = sub.loc[sub[group_col] == control_label, metric_col]
        grp_b = sub.loc[sub[group_col] == treatment_label, metric_col]
        if len(grp_a) == 0 or len(grp_b) == 0:
            continue
        res = proportion_z_test(
            int(grp_a.sum()), len(grp_a), int(grp_b.sum()), len(grp_b), alpha=alpha
        )
        obf_bound = float(boundaries.loc[idx, "z_boundary"])
        rows.append(
            {
                "date": pd.Timestamp(dt).strftime("%Y-%m-%d"),
                "day": idx + 1,
                "cumulative_n": int(len(sub)),
                "rate_a": res.rate_a,
                "rate_b": res.rate_b,
                "abs_lift": res.abs_lift,
                "z_stat": res.z_stat,
                "p_value": round(res.p_value, 6),
                "naive_boundary": round(z_final, 4),
                "obf_boundary": round(obf_bound, 4),
                "naive_peeking_cross": bool(abs(res.z_stat) >= z_final),
                "obf_cross": bool(abs(res.z_stat) >= obf_bound),
            }
        )
    return pd.DataFrame(rows)


def adjust_pvalues(
    p_values: list[float],
    labels: list[str],
    method: str = "fdr_bh",
    alpha: float = DEFAULT_ALPHA,
) -> pd.DataFrame:
    """Apply multiple hypothesis testing correction (bonferroni, holm, fdr_bh)."""
    if len(p_values) != len(labels):
        raise ValueError("p_values and labels must have the same length.")
    reject, p_adj, _, _ = multipletests(p_values, alpha=alpha, method=method)
    return pd.DataFrame(
        {
            "metric": labels,
            "raw_p_value": [float(p) for p in p_values],
            "adjusted_p_value": [float(p) for p in p_adj],
            "method": method,
            "reject_null": [bool(r) for r in reject],
        }
    )


def make_experiment_decision(
    srm_result: SRMResult,
    primary_result: ProportionTestResult | ContinuousTestResult,
    mde_practical: float = 0.0,
    guardrail_results: list[dict[str, Any]] | None = None,
    bayesian_result: BayesianResult | None = None,
    max_expected_loss: float | None = None,
) -> DecisionReport:
    """Automated experiment ship/no-ship decision matrix."""
    reasons: list[str] = []

    if srm_result.srm_detected:
        reasons.append(
            f"SRM detected (chi2={srm_result.chi2_stat}, p={srm_result.p_value:.2e} < {srm_result.alpha}). "
            "Do not trust effect estimates until assignment/logging bug is fixed."
        )
        return DecisionReport(
            status="BLOCKED_SRM", primary_metric=primary_result.metric, reasons=reasons
        )

    reasons.append(
        f"SRM check passed (chi2={srm_result.chi2_stat}, p={srm_result.p_value:.4f})."
    )

    effect = (
        primary_result.abs_lift
        if isinstance(primary_result, ProportionTestResult)
        else primary_result.abs_diff
    )

    guardrail_harm = False
    if guardrail_results:
        for g in guardrail_results:
            if g.get("is_significant") and g.get("abs_diff", 0.0) < 0:
                guardrail_harm = True
                reasons.append(
                    f"Guardrail regression on '{g['metric']}' (diff={g['abs_diff']}, p={g['p_value']:.4f})."
                )

    if primary_result.is_significant:
        if effect > mde_practical and not guardrail_harm:
            reasons.append(
                f"Primary metric '{primary_result.metric}' improved significantly "
                f"(effect={effect:+.6f}, p={primary_result.p_value:.4f}) exceeding practical MDE ({mde_practical})."
            )
            status = "SHIP"
        elif effect < 0:
            reasons.append(
                f"Primary metric '{primary_result.metric}' degraded significantly "
                f"(effect={effect:+.6f}, p={primary_result.p_value:.4f}). Keep control."
            )
            status = "DO_NOT_SHIP"
        else:
            reasons.append(
                f"Primary metric statistically significant (effect={effect:+.6f}, p={primary_result.p_value:.4f}) "
                f"but did not clear practical MDE ({mde_practical}) or guardrail failed."
            )
            status = "ITERATE_EXTEND"
    else:
        reasons.append(
            f"Primary metric '{primary_result.metric}' is not statistically significant "
            f"(effect={effect:+.6f}, p={primary_result.p_value:.4f}, 95% CI=[{primary_result.ci_low:+.6f}, {primary_result.ci_high:+.6f}])."
        )
        status = "DO_NOT_SHIP" if effect <= 0 else "ITERATE_EXTEND"

    if bayesian_result is not None:
        reasons.append(
            f"Bayesian P(B>A)={bayesian_result.prob_b_beats_a:.4f}, "
            f"Expected Loss(B)={bayesian_result.expected_loss_choosing_b:.6f}."
        )
        if status == "SHIP" and max_expected_loss is not None:
            if bayesian_result.expected_loss_choosing_b > max_expected_loss:
                status = "ITERATE_EXTEND"
                reasons.append(
                    f"Bayesian expected loss ({bayesian_result.expected_loss_choosing_b:.6f}) "
                    f"exceeds risk threshold ({max_expected_loss})."
                )

    return DecisionReport(status=status, primary_metric=primary_result.metric, reasons=reasons)

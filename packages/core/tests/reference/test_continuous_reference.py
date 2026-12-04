"""Continuous-metric methods vs SciPy / statsmodels (validation protocol §1)."""

import math

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from experimentlab.contracts import Sidedness
from experimentlab.stats import (
    adjust_p_values,
    bootstrap_ci,
    cohens_d,
    hedges_g,
    mann_whitney_test,
    permutation_test,
    t_test,
)

RTOL = 1e-10
rng = np.random.default_rng(20261203)
Y_C = rng.lognormal(mean=1.0, sigma=0.8, size=300)
Y_T = rng.lognormal(mean=1.1, sigma=0.9, size=280)


@pytest.mark.parametrize("equal_var", [False, True])
@pytest.mark.parametrize("sidedness", [Sidedness.TWO_SIDED, Sidedness.GREATER, Sidedness.LESS])
def test_t_test_matches_scipy(equal_var: bool, sidedness: Sidedness) -> None:
    alt = {"two-sided": "two-sided", "greater": "greater", "less": "less"}[sidedness.value]
    r = t_test(Y_C, Y_T, equal_variances=equal_var, sidedness=sidedness)
    ref = stats.ttest_ind(Y_T, Y_C, equal_var=equal_var, alternative=alt)
    assert r.statistic is not None
    assert r.statistic.value == pytest.approx(ref.statistic, rel=RTOL)
    assert r.statistic.df == pytest.approx(ref.df, rel=RTOL)
    assert r.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    ci = ref.confidence_interval(0.95)
    assert r.confidence_interval is not None
    if math.isfinite(ci.low):
        assert r.confidence_interval.lower == pytest.approx(ci.low, rel=RTOL)
    else:
        assert r.confidence_interval.lower is None
    if math.isfinite(ci.high):
        assert r.confidence_interval.upper == pytest.approx(ci.high, rel=RTOL)
    else:
        assert r.confidence_interval.upper is None


def test_effect_sizes_closed_form() -> None:
    c = np.array([1.0, 2.0, 3.0, 4.0])
    t = np.array([3.0, 4.0, 5.0, 6.0])
    # pooled SD = sd of each = 1.2909944, d = 2 / 1.2909944
    d = 2.0 / np.std(c, ddof=1)
    assert cohens_d(c, t) == pytest.approx(d, rel=1e-12)
    assert hedges_g(c, t) == pytest.approx(d * (1 - 3 / (4 * 8 - 9)), rel=1e-12)


def test_relative_lift_delta_method_closed_form() -> None:
    r = t_test(Y_C, Y_T)
    m_c, m_t = Y_C.mean(), Y_T.mean()
    v_c, v_t = Y_C.var(ddof=1) / Y_C.size, Y_T.var(ddof=1) / Y_T.size
    se = math.sqrt(v_t / m_c**2 + m_t**2 * v_c / m_c**4)
    z = stats.norm.ppf(0.975)
    assert r.lift is not None
    assert r.lift.relative.estimate == pytest.approx(m_t / m_c - 1, rel=1e-12)
    assert r.lift.relative.ci is not None
    assert r.lift.relative.ci.lower == pytest.approx(m_t / m_c - 1 - z * se, rel=1e-12)


@pytest.mark.parametrize("sidedness", [Sidedness.TWO_SIDED, Sidedness.GREATER, Sidedness.LESS])
def test_mann_whitney_matches_scipy(sidedness: Sidedness) -> None:
    r = mann_whitney_test(Y_C, Y_T, sidedness=sidedness)
    ref = stats.mannwhitneyu(Y_T, Y_C, alternative=sidedness.value, method="auto")
    assert r.statistic is not None
    assert r.statistic.value == pytest.approx(ref.statistic, rel=RTOL)
    assert r.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert r.effect_size is not None
    assert r.effect_size.value == pytest.approx(2 * ref.statistic / (Y_C.size * Y_T.size) - 1)


def test_hodges_lehmann_point_estimate() -> None:
    r = mann_whitney_test(Y_C, Y_T)
    assert r.extra["hodges_lehmann_shift"] == pytest.approx(
        float(np.median(np.subtract.outer(Y_T, Y_C)))
    )
    assert r.confidence_interval is not None
    lo, hi = r.confidence_interval.lower, r.confidence_interval.upper
    assert lo is not None
    assert hi is not None
    assert lo < r.extra["hodges_lehmann_shift"] < hi  # type: ignore[operator]


@pytest.mark.parametrize("method", ["BCa", "percentile"])
def test_bootstrap_matches_scipy_same_seed(method: str) -> None:
    r = bootstrap_ci(Y_C, Y_T, method=method, n_resamples=2000, seed=7)  # type: ignore[arg-type]
    ref = stats.bootstrap(
        (Y_T, Y_C),
        lambda t, c, axis: np.mean(t, axis=axis) - np.mean(c, axis=axis),
        n_resamples=2000,
        vectorized=True,
        method=method,
        rng=np.random.default_rng(7),
    )
    assert r.confidence_interval is not None
    assert r.confidence_interval.lower == pytest.approx(ref.confidence_interval.low, rel=1e-8)
    assert r.confidence_interval.upper == pytest.approx(ref.confidence_interval.high, rel=1e-8)


def test_bootstrap_reproducible() -> None:
    a = bootstrap_ci(Y_C, Y_T, statistic="relative_lift", n_resamples=2000, seed=3)
    b = bootstrap_ci(Y_C, Y_T, statistic="relative_lift", n_resamples=2000, seed=3)
    assert a.confidence_interval == b.confidence_interval
    assert a.provenance.seed == 3


def test_permutation_matches_scipy_same_seed() -> None:
    r = permutation_test(Y_C, Y_T, n_resamples=1999, seed=11)
    ref = stats.permutation_test(
        (Y_T, Y_C),
        lambda t, c, axis: np.mean(t, axis=axis) - np.mean(c, axis=axis),
        permutation_type="independent",
        vectorized=True,
        n_resamples=1999,
        rng=np.random.default_rng(11),
    )
    assert r.p_value == pytest.approx(ref.pvalue, rel=1e-12)


@pytest.mark.parametrize(
    ("ours", "sm_name"), [("bonferroni", "bonferroni"), ("holm", "holm"), ("bh", "fdr_bh")]
)
def test_multiple_testing_matches_statsmodels(ours: str, sm_name: str) -> None:
    p = [0.001, 0.04, 0.03, 0.2, 0.0101, 0.8, 0.04]
    r = adjust_p_values(p, ours, alpha=0.05)
    reject, adj, _, _ = multipletests(p, alpha=0.05, method=sm_name)
    np.testing.assert_allclose(r.adjusted_p_values, adj, rtol=1e-12)
    assert list(r.reject) == list(reject)

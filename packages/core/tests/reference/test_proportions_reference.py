"""Binary-metric tests vs SciPy / statsmodels (validation protocol §1: rtol 1e-10)."""

import math

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.contingency_tables import Table2x2
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
    proportions_ztest,
)

from experimentlab.contracts import PracticalSignificance, Sidedness
from experimentlab.stats import (
    BinaryArm,
    binary_counts,
    chi_square_test,
    fisher_exact_test,
    logistic_regression,
    two_proportion_ztest,
    wilson_interval,
)

RTOL = 1e-10
C = BinaryArm("control", 1200, 10_000)
T = BinaryArm("treatment", 1320, 10_000)


@pytest.mark.parametrize(
    ("sidedness", "sm_alt"),
    [
        (Sidedness.TWO_SIDED, "two-sided"),
        (Sidedness.GREATER, "larger"),
        (Sidedness.LESS, "smaller"),
    ],
)
def test_ztest_matches_statsmodels(sidedness: Sidedness, sm_alt: str) -> None:
    r = two_proportion_ztest(C, T, sidedness=sidedness)
    z, p = proportions_ztest([T.successes, C.successes], [T.n, C.n], alternative=sm_alt)
    assert r.statistic is not None
    assert r.statistic.value == pytest.approx(z, rel=RTOL)
    assert r.p_value == pytest.approx(p, rel=RTOL)


def test_wald_ci_matches_statsmodels() -> None:
    r = two_proportion_ztest(C, T)
    lo, hi = confint_proportions_2indep(
        T.successes, T.n, C.successes, C.n, method="wald", compare="diff"
    )
    ci = r.confidence_interval
    assert ci is not None
    assert ci.lower == pytest.approx(lo, rel=RTOL)
    assert ci.upper == pytest.approx(hi, rel=RTOL)


@pytest.mark.parametrize(
    ("c", "t"),
    [
        (C, T),
        (BinaryArm("c", 3, 40), BinaryArm("t", 9, 45)),
        (BinaryArm("c", 0, 30), BinaryArm("t", 4, 30)),
    ],
)
def test_newcombe_ci_matches_statsmodels(c: BinaryArm, t: BinaryArm) -> None:
    r = two_proportion_ztest(c, t, ci_method="newcombe")
    lo, hi = confint_proportions_2indep(
        t.successes, t.n, c.successes, c.n, method="newcomb", compare="diff"
    )
    ci = r.confidence_interval
    assert ci is not None
    assert ci.lower == pytest.approx(lo, rel=1e-9, abs=1e-12)
    assert ci.upper == pytest.approx(hi, rel=1e-9, abs=1e-12)


def test_wilson_matches_statsmodels() -> None:
    for x, n in [(0, 20), (5, 20), (20, 20), (123, 1000)]:
        lo, hi = proportion_confint(x, n, alpha=0.05, method="wilson")
        ours = wilson_interval(x, n, 0.05)
        assert ours == pytest.approx((lo, hi), rel=1e-10, abs=1e-14)


def test_relative_risk_and_odds_ratio_match_table2x2() -> None:
    r = two_proportion_ztest(C, T)
    table = Table2x2(np.array([[T.successes, T.n - T.successes], [C.successes, C.n - C.successes]]))
    assert r.extra["relative_risk"] == pytest.approx(table.riskratio, rel=RTOL)
    assert r.extra["relative_risk_ci"] == pytest.approx(list(table.riskratio_confint()), rel=RTOL)
    assert r.extra["odds_ratio"] == pytest.approx(table.oddsratio, rel=RTOL)
    assert r.extra["odds_ratio_ci"] == pytest.approx(list(table.oddsratio_confint()), rel=RTOL)
    # relative lift CI = RR CI − 1
    assert r.lift is not None
    rel_ci = r.lift.relative.ci
    assert rel_ci is not None
    lo, hi = table.riskratio_confint()
    assert (rel_ci.lower, rel_ci.upper) == pytest.approx((lo - 1, hi - 1), rel=RTOL)


def test_effect_sizes_and_lift() -> None:
    r = two_proportion_ztest(C, T, practical_threshold=0.005)
    assert r.effect_size is not None
    assert r.effect_size.value == pytest.approx(
        2 * math.asin(math.sqrt(0.132)) - 2 * math.asin(math.sqrt(0.12))
    )
    assert r.lift is not None
    assert r.lift.absolute.estimate == pytest.approx(0.012)
    assert r.lift.relative.estimate == pytest.approx(0.1)
    # CI ≈ [0.0028, 0.0212]: excludes 0, estimate ≥ 0.005 but lower bound < 0.005.
    assert r.practical_significance is PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN


@pytest.mark.parametrize(
    ("sidedness", "alt"),
    [(Sidedness.TWO_SIDED, "two-sided"), (Sidedness.GREATER, "greater"), (Sidedness.LESS, "less")],
)
def test_fisher_matches_scipy(sidedness: Sidedness, alt: str) -> None:
    c, t = BinaryArm("c", 3, 40), BinaryArm("t", 11, 42)
    r = fisher_exact_test(c, t, sidedness=sidedness)
    table = np.array([[11, 31], [3, 37]])
    ref = stats.fisher_exact(table, alternative=alt)
    assert r.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    cond = stats.contingency.odds_ratio(table, kind="conditional")
    assert r.effect_size is not None
    assert r.effect_size.value == pytest.approx(cond.statistic, rel=RTOL)
    ci = cond.confidence_interval(0.95, alternative=alt)
    assert r.confidence_interval is not None
    assert r.confidence_interval.lower == pytest.approx(ci.low, rel=1e-8, abs=1e-12)
    if math.isfinite(ci.high):
        assert r.confidence_interval.upper == pytest.approx(ci.high, rel=1e-8)
    else:
        assert r.confidence_interval.upper is None


@pytest.mark.parametrize("correction", [False, True])
def test_chi_square_matches_scipy(correction: bool) -> None:
    arms = (BinaryArm("a", 100, 1000), BinaryArm("b", 130, 1000), BinaryArm("c", 115, 980))
    r = chi_square_test(arms[:2] if correction else arms, correction=correction)
    used = arms[:2] if correction else arms
    table = np.array([[a.successes, a.n - a.successes] for a in used])
    ref = stats.chi2_contingency(table, correction=correction)
    assert r.statistic is not None
    assert r.statistic.value == pytest.approx(ref.statistic, rel=RTOL)
    assert r.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert r.statistic.df == ref.dof


def test_logistic_matches_statsmodels() -> None:
    rng = np.random.default_rng(1)
    n = 4000
    t = rng.integers(0, 2, n)
    x = rng.normal(size=n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(-1.5 + 0.3 * t + 0.5 * x)))).astype(int)
    cov = pd.DataFrame({"x": x})
    r = logistic_regression(y, t, cov, robust=False)
    ref = sm.Logit(y, sm.add_constant(np.column_stack([t, x]))).fit(disp=0)
    assert r.extra["coefficients"]["treatment"] == pytest.approx(ref.params[1], rel=1e-8)  # type: ignore[index]
    assert r.effect_size is not None
    assert r.effect_size.value == pytest.approx(math.exp(ref.params[1]), rel=1e-8)
    assert r.p_value == pytest.approx(ref.pvalues[1], rel=1e-6)
    robust = logistic_regression(y, t, robust=True)
    ref_r = sm.Logit(y, sm.add_constant(t.astype(float))).fit(disp=0, cov_type="HC1")
    assert robust.p_value == pytest.approx(ref_r.pvalues[1], rel=1e-6)


def test_binary_counts() -> None:
    y = np.array([1, 0, 1, np.nan, 1, 0])
    t = np.array(["a", "a", "b", "b", "b", "a"], dtype=object)
    c, tr = binary_counts(y, t, "a", "b")
    assert (c.successes, c.n, tr.successes, tr.n) == (1, 3, 2, 2)

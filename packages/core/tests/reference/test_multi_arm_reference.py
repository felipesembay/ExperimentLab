"""T3.1 same-formula agreement: protocol rtol1e-10/atol1e-12."""

import numpy as np
import pytest
from scipy import stats

from experimentlab.stats import kruskal_wallis, one_way_anova

RTOL, ATOL = 1e-10, 1e-12


def samples(seed: int, *, tied: bool = False) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    groups = {
        "control": rng.normal(0, 1, 120),
        "variant-b": rng.normal(0.2, 2, 80),
        "variant-c": rng.normal(-0.1, 3, 40),
    }
    return {k: np.round(v) if tied else v for k, v in groups.items()}


@pytest.mark.parametrize("seed", [1, 17, 20261207])
@pytest.mark.parametrize("equal_variances", [False, True])
def test_anova_matches_scipy_and_welch_formula(seed: int, equal_variances: bool) -> None:
    groups = samples(seed)
    result = one_way_anova(groups, alpha=0.01, equal_variances=equal_variances)
    ref = stats.f_oneway(*groups.values(), equal_var=equal_variances)
    assert result.statistic is not None
    assert result.statistic.value == pytest.approx(ref.statistic, rel=RTOL, abs=ATOL)
    assert result.p_value == pytest.approx(ref.pvalue, rel=RTOL, abs=ATOL)
    assert result.statistic.df == 2
    assert result.provenance.params["alpha"] == 0.01
    n = np.array([len(y) for y in groups.values()])
    if equal_variances:
        assert result.extra["df_denom"] == sum(n) - 3
    else:
        means = np.array([y.mean() for y in groups.values()])
        weights = n / [y.var(ddof=1) for y in groups.values()]
        a = sum((1 - weights / sum(weights)) ** 2 / (n - 1))
        f = sum(weights * (means - sum(weights * means) / sum(weights)) ** 2) / 2
        f /= 1 + 2 * a / 8
        assert result.statistic.value == pytest.approx(f, rel=RTOL, abs=ATOL)
        assert result.extra["df_denom"] == pytest.approx(8 / (3 * a), rel=RTOL, abs=ATOL)


@pytest.mark.parametrize("equal_variances", [False, True])
def test_two_arm_anova_is_matching_t_squared(equal_variances: bool) -> None:
    c, t = list(samples(34).values())[:2]
    result = one_way_anova({"control": c, "treatment": t}, equal_variances=equal_variances)
    ref = stats.ttest_ind(t, c, equal_var=equal_variances)
    assert result.statistic is not None
    assert result.statistic.value == pytest.approx(ref.statistic**2, rel=RTOL, abs=ATOL)
    assert result.p_value == pytest.approx(ref.pvalue, rel=RTOL, abs=ATOL)
    assert result.extra["df_denom"] == pytest.approx(ref.df, rel=RTOL, abs=ATOL)


@pytest.mark.parametrize("tied", [False, True])
def test_kruskal_matches_scipy_with_ties(tied: bool) -> None:
    groups = samples(6, tied=tied)
    result = kruskal_wallis(groups)
    ref = stats.kruskal(*groups.values())
    assert result.statistic is not None
    assert result.statistic.value == pytest.approx(ref.statistic, rel=RTOL, abs=ATOL)
    assert result.statistic.df == 2
    assert result.p_value == pytest.approx(ref.pvalue, rel=RTOL, abs=ATOL)


def test_anova_on_skewed_unequal_groups_is_still_explicit() -> None:
    groups = {k: np.exp(v) for k, v in samples(48).items()}
    for equal in [False, True]:
        result = one_way_anova(groups, equal_variances=equal)
        ref = stats.f_oneway(*groups.values(), equal_var=equal)
        assert result.statistic is not None
        assert result.statistic.value == pytest.approx(ref.statistic, rel=RTOL, abs=ATOL)
        assert result.p_value == pytest.approx(ref.pvalue, rel=RTOL, abs=ATOL)
    assert any("skewness" in warning for warning in result.warnings)

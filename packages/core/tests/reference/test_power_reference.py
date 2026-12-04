"""Power analysis vs statsmodels and closed forms (validation protocol §1)."""

import math

import pytest
from scipy import stats
from statsmodels.stats.power import TTestIndPower
from statsmodels.stats.proportion import power_proportions_2indep

from experimentlab.contracts import Direction, Sidedness
from experimentlab.power import (
    mde_two_means,
    mde_two_proportions,
    power_two_means,
    power_two_proportions,
    sample_size_two_means,
    sample_size_two_proportions,
)


@pytest.mark.parametrize(
    ("baseline", "mde", "k", "n"),
    [
        (0.10, 0.02, 1.0, 3841),
        (0.10, 0.02, 1.0, 5000),
        (0.03, 0.006, 2.0, 20000),
        (0.5, 0.05, 0.5, 2000),
    ],
)
def test_power_proportions_matches_statsmodels(
    baseline: float, mde: float, k: float, n: int
) -> None:
    ours = power_two_proportions(baseline, mde, n, allocation_ratio=k)
    # statsmodels: diff = prop1 - prop2, prop2 = control, nobs1 = treatment, ratio = nobs2/nobs1.
    sm = power_proportions_2indep(mde, baseline, k * n, ratio=1.0 / k, alpha=0.05).power
    # Same formula except statsmodels adds the opposite-tail rejection probability:
    # agreement within rtol 1e-2 (protocol: same estimand, different numerical detail).
    assert ours == pytest.approx(sm, rel=1e-2)


def test_sample_size_proportions_closed_form() -> None:
    # Hand computation of the documented formula for p_C = 0.10, p_T = 0.12, k = 1.
    p_c, p_t = 0.10, 0.12
    p_bar = (p_c + p_t) / 2
    z_a, z_b = stats.norm.ppf(0.975), stats.norm.ppf(0.8)
    n = (
        z_a * math.sqrt(2 * p_bar * (1 - p_bar))
        + z_b * math.sqrt(p_c * (1 - p_c) + p_t * (1 - p_t))
    ) ** 2 / 0.02**2
    r = sample_size_two_proportions(0.10, 0.02)
    assert r.n_control == math.ceil(n)
    assert r.n_treatment == r.n_control
    assert r.n_total == 2 * r.n_control
    assert r.mde_relative == pytest.approx(0.2)


def test_relative_mde_equivalent_to_absolute() -> None:
    a = sample_size_two_proportions(0.10, 0.02)
    b = sample_size_two_proportions(0.10, 0.20, relative=True)
    assert a.n_control == b.n_control


def test_achieved_power_at_sample_size_meets_target() -> None:
    r = sample_size_two_proportions(0.10, 0.02, allocation_ratio=1.5)
    assert power_two_proportions(0.10, 0.02, r.n_control, allocation_ratio=1.5) >= 0.8 - 1e-9
    assert power_two_proportions(0.10, 0.02, r.n_control - 1, allocation_ratio=1.5) < 0.8 + 1e-3


def test_one_sided_requires_fewer_units() -> None:
    two = sample_size_two_proportions(0.10, 0.02)
    one = sample_size_two_proportions(0.10, 0.02, sidedness=Sidedness.GREATER)
    assert one.n_control < two.n_control


def test_decrease_direction_differs_from_increase() -> None:
    inc = sample_size_two_proportions(0.10, 0.02, direction=Direction.INCREASE)
    dec = sample_size_two_proportions(0.10, 0.02, direction=Direction.DECREASE)
    assert dec.n_control < inc.n_control  # variance is smaller near 0


def test_mde_proportions_inverts_power() -> None:
    n = 3841
    delta = mde_two_proportions(0.10, n)
    assert power_two_proportions(0.10, delta, n) == pytest.approx(0.8, abs=1e-9)
    dec = mde_two_proportions(0.10, n, direction=Direction.DECREASE)
    assert power_two_proportions(0.10, dec, n, direction=Direction.DECREASE) == pytest.approx(
        0.8, abs=1e-9
    )


@pytest.mark.parametrize(("d", "k"), [(0.25, 1.0), (0.25, 2.0), (0.5, 0.5), (0.1, 1.0)])
def test_power_means_student_matches_statsmodels_exactly(d: float, k: float) -> None:
    sd = 2.0
    n = 150
    ours = power_two_means(d * sd, sd, n, allocation_ratio=k, equal_variances=True)
    sm = TTestIndPower().power(d, n, 0.05, ratio=k)
    assert ours == pytest.approx(sm, rel=1e-10)


def test_power_means_welch_equals_student_when_balanced() -> None:
    a = power_two_means(0.5, 2.0, 200, equal_variances=False)
    b = power_two_means(0.5, 2.0, 200, equal_variances=True)
    assert a == pytest.approx(b, rel=1e-12)


def test_sample_size_means_minimal_integer() -> None:
    r = sample_size_two_means(0.5, 2.0, equal_variances=True)
    sm = TTestIndPower().solve_power(effect_size=0.25, alpha=0.05, power=0.8, ratio=1.0)
    assert r.n_control == math.ceil(sm)
    assert power_two_means(0.5, 2.0, r.n_control - 1, equal_variances=True) < 0.8


def test_sample_size_means_unequal_variances_and_alloc() -> None:
    r = sample_size_two_means(1.0, 3.0, sd_treatment=6.0, allocation_ratio=2.0, baseline_mean=10.0)
    assert r.n_treatment == math.ceil(2.0 * r.n_control)
    assert power_two_means(1.0, 3.0, r.n_control, sd_treatment=6.0, allocation_ratio=2.0) >= 0.8
    assert r.mde_relative == pytest.approx(0.1)


def test_mde_means_inverts_power_and_handles_large_ncp() -> None:
    delta = mde_two_means(2.0, 400)
    assert power_two_means(delta, 2.0, 400) == pytest.approx(0.8, abs=1e-9)
    # extreme noncentrality must not produce NaN
    assert power_two_means(5.0, 1.0, 1000) == pytest.approx(1.0)


def test_one_sided_means_power() -> None:
    p1 = power_two_means(0.5, 2.0, 200, sidedness=Sidedness.GREATER, equal_variances=True)
    sm = TTestIndPower().power(0.25, 200, 0.05, ratio=1.0, alternative="larger")
    assert p1 == pytest.approx(sm, rel=1e-10)

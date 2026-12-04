import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from experimentlab.contracts import Sidedness
from experimentlab.power import (
    apply_design_effect,
    design_effect,
    duration_vs_traffic,
    experiment_duration,
    mde_two_means,
    mde_two_proportions,
    power_two_means,
    power_two_proportions,
    power_vs_effect_means,
    power_vs_sample_size_proportions,
    sample_size_multi_arm_means,
    sample_size_multi_arm_proportions,
    sample_size_two_means,
    sample_size_two_proportions,
    sample_size_vs_mde_means,
    sample_size_vs_mde_proportions,
    sqrt_m_allocation_ratio,
)
from experimentlab.power._common import adjusted_alpha, ceil_int


@settings(max_examples=60, deadline=None)
@given(
    baseline=st.floats(0.01, 0.6),
    rel=st.floats(0.02, 0.5),
    factor=st.floats(1.1, 3.0),
)
def test_sample_size_decreases_with_mde(baseline: float, rel: float, factor: float) -> None:
    small = sample_size_two_proportions(baseline, rel, relative=True)
    big = sample_size_two_proportions(
        baseline, min(rel * factor, 0.9 / baseline - 1.0), relative=True
    )
    assert big.n_control <= small.n_control


@settings(max_examples=60, deadline=None)
@given(n=st.integers(10, 100_000), m=st.integers(1, 5))
def test_power_increases_with_n(n: int, m: int) -> None:
    assert power_two_proportions(0.2, 0.01, n * (m + 1)) >= power_two_proportions(0.2, 0.01, n)
    assert power_two_means(0.1, 1.0, n * (m + 1) + 2) >= power_two_means(0.1, 1.0, n + 2)


def test_input_validation() -> None:
    with pytest.raises(ValueError, match="baseline"):
        sample_size_two_proportions(1.2, 0.01)
    with pytest.raises(ValueError, match="mde"):
        sample_size_two_proportions(0.1, -0.01)
    with pytest.raises(ValueError, match="outside"):
        sample_size_two_proportions(0.95, 0.1)
    with pytest.raises(ValueError, match="alpha"):
        sample_size_two_proportions(0.1, 0.01, alpha=0.0)
    with pytest.raises(ValueError, match="power"):
        sample_size_two_proportions(0.1, 0.01, power=1.0)
    with pytest.raises(ValueError, match="n_control"):
        power_two_proportions(0.1, 0.01, 0)
    with pytest.raises(ValueError, match="n_control"):
        mde_two_proportions(0.1, 0)
    with pytest.raises(ValueError, match="2 units"):
        power_two_means(0.1, 1.0, 1)
    with pytest.raises(ValueError, match="2 units"):
        mde_two_means(1.0, 1)
    with pytest.raises(ValueError, match="sd_control"):
        sample_size_two_means(0.1, 0.0)
    with pytest.raises(ValueError, match="not reachable"):
        mde_two_proportions(0.5, 2, power=0.99)


def test_rare_event_warning() -> None:
    r = sample_size_two_proportions(0.001, 2.0, relative=True, power=0.5, alpha=0.2)
    assert any("normal approximation" in w for w in r.warnings)


def test_small_sample_means_warning() -> None:
    r = sample_size_two_means(2.0, 1.0)
    assert r.n_control < 30
    assert r.warnings


def test_adjusted_alpha() -> None:
    assert adjusted_alpha(0.05, 4, "bonferroni") == pytest.approx(0.0125)
    assert adjusted_alpha(0.05, 4, "Holm") == pytest.approx(0.0125)
    assert adjusted_alpha(0.05, 4, "none") == 0.05
    with pytest.raises(ValueError, match="unsupported"):
        adjusted_alpha(0.05, 2, "bh")
    with pytest.raises(ValueError, match="n_comparisons"):
        adjusted_alpha(0.05, 0, "holm")


def test_ceil_int_robust_to_float_noise() -> None:
    assert ceil_int(100.0000000001) == 100
    assert ceil_int(100.01) == 101


def test_multi_arm_uses_adjusted_alpha() -> None:
    two = sample_size_two_proportions(0.1, 0.02)
    three = sample_size_multi_arm_proportions(0.1, 0.02, n_treatments=3)
    assert three.alpha_per_comparison == pytest.approx(0.05 / 3)
    assert three.n_control > two.n_control
    assert three.n_arms == 4
    assert three.n_total == three.n_control + 3 * three.n_treatment
    means = sample_size_multi_arm_means(0.5, 2.0, 2, allocation_ratio=sqrt_m_allocation_ratio(2))
    assert means.allocation_ratio == pytest.approx(1 / math.sqrt(2))
    with pytest.raises(ValueError, match="n_treatments"):
        sqrt_m_allocation_ratio(0)


def test_design_effect() -> None:
    assert design_effect(1, 0.3) == 1.0
    assert design_effect(21, 0.05) == pytest.approx(2.0)
    assert design_effect(20, 0.05, cv_cluster_size=0.5) == pytest.approx(1 + (1.25 * 20 - 1) * 0.05)
    for bad in [(0.5, 0.1, 0.0), (10, 1.5, 0.0), (10, 0.1, -1.0)]:
        with pytest.raises(ValueError, match="must be"):
            design_effect(*bad)


def test_apply_design_effect() -> None:
    base = sample_size_two_proportions(0.1, 0.02)
    r = apply_design_effect(base, mean_cluster_size=21, icc=0.05)
    assert r.design_effect == pytest.approx(2.0)
    assert r.n_control == 2 * base.n_control
    assert r.clusters_control == math.ceil(r.n_control / 21)
    assert not any("clusters per arm" in w for w in r.warnings)
    few = apply_design_effect(sample_size_two_proportions(0.1, 0.1), 200, 0.01)
    assert any("clusters per arm" in w for w in few.warnings)


def test_duration() -> None:
    d = experiment_duration(10_000, 1_000, 0.5)
    assert d.days == 20
    assert d.weeks_rounded_days == 21
    assert not d.warnings
    short = experiment_duration(100, 1_000)
    assert short.days == 1
    assert short.warnings
    with pytest.raises(ValueError, match="n_total"):
        experiment_duration(0, 10)
    with pytest.raises(ValueError, match="exposure_fraction"):
        experiment_duration(10, 10, 0.0)


def test_curves() -> None:
    c1 = sample_size_vs_mde_proportions(0.1, [0.01, 0.02, 0.04])
    ys = [p.y for p in c1.points]
    assert ys == sorted(ys, reverse=True)
    c1r = sample_size_vs_mde_proportions(0.1, [0.1, 0.2], relative=True)
    assert c1r.x_name == "mde_relative"
    c2 = power_vs_sample_size_proportions(0.1, 0.02, [500, 1000, 4000])
    assert [p.y for p in c2.points] == sorted(p.y for p in c2.points)
    c3 = power_vs_effect_means(1.0, 100, [0.1, 0.3, 0.5], sidedness=Sidedness.TWO_SIDED)
    assert c3.points[-1].y > c3.points[0].y
    c4 = sample_size_vs_mde_means(1.0, [0.2, 0.4])
    assert c4.points[0].y > c4.points[1].y
    c5 = duration_vs_traffic(10_000, [100, 1000])
    assert c5.points[0].y == 100

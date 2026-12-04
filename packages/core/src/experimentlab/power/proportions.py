"""Power analysis for the difference of two independent proportions.

Normal approximation with the variance under H0 evaluated at the pooled proportion
and the variance under H1 unpooled (docs/statistics/power-analysis.md §1). For a
two-sided test the negligible probability of rejecting in the wrong tail is ignored,
as is standard.
"""

import math

from scipy import optimize, stats

from experimentlab.contracts import Direction, PowerResult, Sidedness
from experimentlab.power._common import (
    adjusted_alpha,
    ceil_int,
    validate_positive,
    validate_probability,
    z_alpha,
    z_beta,
)

METHOD = "normal_approx_pooled_h0_unpooled_h1"
_ASSUMPTIONS = (
    "Independent units randomized to arms.",
    "Normal approximation to the sampling distribution of the difference in proportions.",
    "Baseline proportion known (estimated from historical data).",
)


def _treatment_rate(baseline: float, mde: float, relative: bool, direction: Direction) -> float:
    delta = baseline * mde if relative else mde
    p_t = baseline + delta if direction is Direction.INCREASE else baseline - delta
    if not 0.0 < p_t < 1.0:
        raise ValueError(f"treatment proportion {p_t:.6g} implied by MDE is outside (0, 1)")
    return p_t


def _sd_terms(p_c: float, p_t: float, k: float) -> tuple[float, float]:
    p_bar = (p_c + k * p_t) / (1.0 + k)
    sd0 = math.sqrt(p_bar * (1.0 - p_bar) * (1.0 + 1.0 / k))
    sd1 = math.sqrt(p_c * (1.0 - p_c) + p_t * (1.0 - p_t) / k)
    return sd0, sd1


def _power_from_n(p_c: float, p_t: float, n_control: float, k: float, z_a: float) -> float:
    sd0, sd1 = _sd_terms(p_c, p_t, k)
    delta = abs(p_t - p_c)
    return float(stats.norm.cdf((delta * math.sqrt(n_control) - z_a * sd0) / sd1))


def _warnings(p_c: float, p_t: float, n_c: int, n_t: int) -> tuple[str, ...]:
    expected = min(n_c * p_c, n_c * (1 - p_c), n_t * p_t, n_t * (1 - p_t))
    if expected < 10:
        return (
            "Expected successes or failures below 10 in an arm: the normal approximation "
            "may be inaccurate; prefer exact or simulation-based power.",
        )
    return ()


def _validate(baseline: float, mde: float, allocation_ratio: float) -> None:
    validate_probability("baseline", baseline)
    validate_positive("mde", mde)
    validate_positive("allocation_ratio", allocation_ratio)


def sample_size_two_proportions(
    baseline: float,
    mde: float,
    *,
    relative: bool = False,
    direction: Direction = Direction.INCREASE,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
    n_comparisons: int = 1,
    correction: str = "bonferroni",
) -> PowerResult:
    """Sample size per arm to detect ``mde`` with the requested power.

    ``allocation_ratio`` k = n_treatment / n_control. ``mde`` is absolute unless
    ``relative=True`` (fraction of the baseline, e.g. 0.05 = +5 %).
    """
    _validate(baseline, mde, allocation_ratio)
    a_star = adjusted_alpha(alpha, n_comparisons, correction)
    p_c = baseline
    p_t = _treatment_rate(baseline, mde, relative, direction)
    k = allocation_ratio
    sd0, sd1 = _sd_terms(p_c, p_t, k)
    delta = abs(p_t - p_c)
    n_c_float = ((z_alpha(a_star, sidedness) * sd0 + z_beta(power) * sd1) / delta) ** 2
    n_c = ceil_int(n_c_float)
    n_t = ceil_int(k * n_c)
    return PowerResult(
        method=METHOD,
        metric_type="binary",
        sidedness=sidedness,
        alpha=alpha,
        alpha_per_comparison=a_star,
        power=power,
        baseline=baseline,
        mde_absolute=delta,
        mde_relative=delta / baseline,
        allocation_ratio=k,
        n_control=n_c,
        n_treatment=n_t,
        n_arms=n_comparisons + 1,
        n_total=n_c + n_comparisons * n_t,
        assumptions=_ASSUMPTIONS,
        warnings=_warnings(p_c, p_t, n_c, n_t),
    )


def power_two_proportions(
    baseline: float,
    mde: float,
    n_control: int,
    *,
    relative: bool = False,
    direction: Direction = Direction.INCREASE,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
) -> float:
    """Prospective power for a planned ``n_control`` (n_treatment = k * n_control)."""
    _validate(baseline, mde, allocation_ratio)
    if n_control < 1:
        raise ValueError("n_control must be >= 1")
    p_t = _treatment_rate(baseline, mde, relative, direction)
    return _power_from_n(baseline, p_t, n_control, allocation_ratio, z_alpha(alpha, sidedness))


def mde_two_proportions(
    baseline: float,
    n_control: int,
    *,
    direction: Direction = Direction.INCREASE,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
) -> float:
    """Smallest absolute difference detectable with ``power`` for the given sample size."""
    validate_probability("baseline", baseline)
    validate_probability("power", power)
    validate_positive("allocation_ratio", allocation_ratio)
    if n_control < 1:
        raise ValueError("n_control must be >= 1")
    z_a = z_alpha(alpha, sidedness)
    upper = (1.0 - baseline if direction is Direction.INCREASE else baseline) - 1e-12

    def gap(delta: float) -> float:
        p_t = baseline + delta if direction is Direction.INCREASE else baseline - delta
        return _power_from_n(baseline, p_t, n_control, allocation_ratio, z_a) - power

    if gap(upper) < 0:
        raise ValueError("requested power is not reachable within the valid range of effects")
    return float(optimize.brentq(gap, 1e-12, upper, xtol=1e-12))

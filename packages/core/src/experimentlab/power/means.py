"""Power analysis for the difference of two independent means.

Power is computed with the noncentral t distribution. By default the Welch
(Satterthwaite) degrees of freedom are used, consistent with the default Welch
analysis; with ``equal_variances=True`` Student's df = n_C + n_T - 2 is used
(docs/statistics/power-analysis.md §2).
"""

import math

from scipy import optimize, stats

from experimentlab.contracts import PowerResult, Sidedness
from experimentlab.power._common import (
    adjusted_alpha,
    ceil_int,
    validate_positive,
    validate_probability,
    z_alpha,
    z_beta,
)

_ASSUMPTIONS = (
    "Independent units randomized to arms.",
    "Standard deviations known in advance (estimated from historical data).",
    "Sampling distribution of the mean difference approximately normal (CLT).",
)


def _df(sd_c: float, sd_t: float, n_c: float, n_t: float, equal_variances: bool) -> float:
    if equal_variances:
        return n_c + n_t - 2.0
    a = sd_c**2 / n_c
    b = sd_t**2 / n_t
    return (a + b) ** 2 / (a**2 / (n_c - 1.0) + b**2 / (n_t - 1.0))


def _power(
    delta: float,
    sd_c: float,
    sd_t: float,
    n_c: float,
    k: float,
    alpha: float,
    sidedness: Sidedness,
    equal_variances: bool,
) -> float:
    n_t = k * n_c
    if equal_variances:
        sp = math.sqrt(((n_c - 1) * sd_c**2 + (n_t - 1) * sd_t**2) / (n_c + n_t - 2))
        se = sp * math.sqrt(1.0 / n_c + 1.0 / n_t)
    else:
        se = math.sqrt(sd_c**2 / n_c + sd_t**2 / n_t)
    df = _df(sd_c, sd_t, n_c, n_t, equal_variances)
    ncp = abs(delta) / se
    if sidedness is Sidedness.TWO_SIDED:
        t_crit = float(stats.t.ppf(1.0 - alpha / 2.0, df))
        return min(1.0, _nct_sf(t_crit, df, ncp) + _nct_cdf_lower(-t_crit, df, ncp))
    t_crit = float(stats.t.ppf(1.0 - alpha, df))
    return _nct_sf(t_crit, df, ncp)


def _nct_sf(t: float, df: float, ncp: float) -> float:
    """Upper tail of the noncentral t, guarding against NaN returned by SciPy in extreme tails."""
    value = float(stats.nct.sf(t, df, ncp))
    if math.isnan(value):
        value = float(stats.norm.sf(t - ncp))  # large-ncp normal approximation
    return value


def _nct_cdf_lower(t: float, df: float, ncp: float) -> float:
    """Lower tail P(T <= t) for t far below ncp; SciPy may return NaN where it underflows."""
    value = float(stats.nct.cdf(t, df, ncp))
    if math.isnan(value):
        value = float(stats.norm.cdf(t - ncp))
    return value


def _validate(mde: float, sd_c: float, sd_t: float, k: float) -> None:
    validate_positive("mde", mde)
    validate_positive("sd_control", sd_c)
    validate_positive("sd_treatment", sd_t)
    validate_positive("allocation_ratio", k)


def power_two_means(
    mde: float,
    sd_control: float,
    n_control: int,
    *,
    sd_treatment: float | None = None,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
    equal_variances: bool = False,
) -> float:
    """Prospective power to detect an absolute mean difference ``mde``."""
    sd_t = sd_control if sd_treatment is None else sd_treatment
    _validate(mde, sd_control, sd_t, allocation_ratio)
    validate_probability("alpha", alpha)
    if n_control < 2 or allocation_ratio * n_control < 2:
        raise ValueError("each arm needs at least 2 units")
    return _power(
        mde, sd_control, sd_t, n_control, allocation_ratio, alpha, sidedness, equal_variances
    )


def sample_size_two_means(
    mde: float,
    sd_control: float,
    *,
    sd_treatment: float | None = None,
    baseline_mean: float | None = None,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
    equal_variances: bool = False,
    n_comparisons: int = 1,
    correction: str = "bonferroni",
) -> PowerResult:
    """Smallest n_control (integer) reaching ``power`` under the noncentral t model.

    Starts from the normal-approximation formula
    n_C = (z_a + z_b)^2 (sd_C^2 + sd_T^2 / k) / mde^2 and increments until the
    exact t-based power reaches the target.
    """
    sd_t = sd_control if sd_treatment is None else sd_treatment
    k = allocation_ratio
    _validate(mde, sd_control, sd_t, k)
    validate_probability("power", power)
    a_star = adjusted_alpha(alpha, n_comparisons, correction)
    z_a = z_alpha(a_star, sidedness)
    approx = (z_a + z_beta(power)) ** 2 * (sd_control**2 + sd_t**2 / k) / mde**2
    n_c = max(2, ceil_int(approx), math.ceil(2.0 / k))
    # Normal approximation underestimates n slightly; t-based power is monotone in n.
    while _power(mde, sd_control, sd_t, n_c, k, a_star, sidedness, equal_variances) < power:
        n_c += 1
    n_t = ceil_int(k * n_c)
    warnings: list[str] = []
    if min(n_c, n_t) < 30:
        warnings.append(
            "Fewer than 30 units per arm: the t approximation relies on near-normal outcomes."
        )
    return PowerResult(
        method="noncentral_t_" + ("student" if equal_variances else "welch"),
        metric_type="continuous",
        sidedness=sidedness,
        alpha=alpha,
        alpha_per_comparison=a_star,
        power=power,
        baseline=baseline_mean,
        mde_absolute=mde,
        mde_relative=(mde / baseline_mean) if baseline_mean else None,
        allocation_ratio=k,
        n_control=n_c,
        n_treatment=n_t,
        n_arms=n_comparisons + 1,
        n_total=n_c + n_comparisons * n_t,
        assumptions=_ASSUMPTIONS,
        warnings=tuple(warnings),
    )


def mde_two_means(
    sd_control: float,
    n_control: int,
    *,
    sd_treatment: float | None = None,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
    equal_variances: bool = False,
) -> float:
    """Smallest absolute mean difference detectable with ``power``."""
    sd_t = sd_control if sd_treatment is None else sd_treatment
    _validate(1.0, sd_control, sd_t, allocation_ratio)
    validate_probability("power", power)
    validate_probability("alpha", alpha)
    if n_control < 2 or allocation_ratio * n_control < 2:
        raise ValueError("each arm needs at least 2 units")

    def gap(delta: float) -> float:
        return (
            _power(
                delta,
                sd_control,
                sd_t,
                n_control,
                allocation_ratio,
                alpha,
                sidedness,
                equal_variances,
            )
            - power
        )

    se = math.sqrt(sd_control**2 / n_control + sd_t**2 / (allocation_ratio * n_control))
    upper = 10.0 * se
    while gap(upper) < 0:
        upper *= 2.0
    return float(optimize.brentq(gap, 1e-12 * se, upper, xtol=1e-12 * se))

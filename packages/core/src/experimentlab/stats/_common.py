"""Helpers shared by statistical tests."""

import math
from collections.abc import Callable, Mapping
from typing import Literal

from scipy import stats

from experimentlab import __version__
from experimentlab.contracts import (
    ConfidenceInterval,
    Hypotheses,
    PracticalSignificance,
    Provenance,
    Sidedness,
)


def validate_alpha(alpha: float) -> None:
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")


def provenance(params: Mapping[str, object], seed: int | None = None) -> Provenance:
    return Provenance(engine_version=__version__, seed=seed, params=dict(params))


def hypotheses(parameter: str, sidedness: Sidedness) -> Hypotheses:
    """Hypotheses about ``parameter`` = theta_T - theta_C (or another contrast)."""
    alt = {
        Sidedness.TWO_SIDED: f"{parameter} ≠ 0",
        Sidedness.GREATER: f"{parameter} > 0",
        Sidedness.LESS: f"{parameter} < 0",
    }[sidedness]
    return Hypotheses(null=f"{parameter} = 0", alternative=alt, sidedness=sidedness)


def normal_p_value(z: float, sidedness: Sidedness) -> float:
    if sidedness is Sidedness.TWO_SIDED:
        return float(2.0 * stats.norm.sf(abs(z)))
    if sidedness is Sidedness.GREATER:
        return float(stats.norm.sf(z))
    return float(stats.norm.cdf(z))


def normal_ci(
    estimate: float, se: float, alpha: float, sidedness: Sidedness, method: str
) -> ConfidenceInterval:
    """Wald-type interval; one-sided tests get a one-sided interval (open bound = None)."""
    if sidedness is Sidedness.TWO_SIDED:
        z = float(stats.norm.ppf(1.0 - alpha / 2.0))
        return ConfidenceInterval(
            level=1.0 - alpha, lower=estimate - z * se, upper=estimate + z * se, method=method
        )
    z = float(stats.norm.ppf(1.0 - alpha))
    if sidedness is Sidedness.GREATER:
        return ConfidenceInterval(
            level=1.0 - alpha, lower=estimate - z * se, upper=None, method=method
        )
    return ConfidenceInterval(level=1.0 - alpha, lower=None, upper=estimate + z * se, method=method)


def shift_ci(
    ci: ConfidenceInterval, offset: float, method: str | None = None
) -> ConfidenceInterval:
    return ConfidenceInterval(
        level=ci.level,
        lower=None if ci.lower is None else ci.lower + offset,
        upper=None if ci.upper is None else ci.upper + offset,
        method=method or ci.method,
    )


def transform_ci(
    ci: ConfidenceInterval, fn: Callable[[float], float], method: str
) -> ConfidenceInterval:
    """Apply a monotone increasing transformation to both bounds."""
    return ConfidenceInterval(
        level=ci.level,
        lower=None if ci.lower is None else fn(ci.lower),
        upper=None if ci.upper is None else fn(ci.upper),
        method=method,
    )


def classify_practical(
    ci: ConfidenceInterval | None, estimate: float | None, threshold: float | None
) -> PracticalSignificance:
    """Practical-significance classification (docs/statistics/frequentist-mvp.md).

    ``threshold`` is the absolute practically relevant effect (e.g. the plan's MDE),
    on the same scale as ``estimate`` and the CI.
    """
    if threshold is None or ci is None or estimate is None or math.isnan(estimate):
        return PracticalSignificance.NOT_ASSESSED
    if threshold <= 0:
        raise ValueError("practical threshold must be positive")
    lo = -math.inf if ci.lower is None else ci.lower
    hi = math.inf if ci.upper is None else ci.upper
    excludes_zero = lo > 0 or hi < 0
    if excludes_zero and (lo >= threshold or hi <= -threshold):
        return PracticalSignificance.SIGNIFICANT_AND_PRACTICAL
    if excludes_zero and abs(estimate) < threshold:
        return PracticalSignificance.SIGNIFICANT_NOT_PRACTICAL
    if excludes_zero:
        # Estimate reaches the threshold but the interval still includes smaller effects.
        return PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN
    if -threshold < lo and hi < threshold:
        return PracticalSignificance.NO_PRACTICAL_EFFECT_SUPPORTED
    return PracticalSignificance.INCONCLUSIVE


ScipyAlternative = Literal["two-sided", "less", "greater"]


def scipy_alternative(sidedness: Sidedness) -> ScipyAlternative:
    """Map our sidedness (about theta_T − theta_C) to SciPy's ``alternative`` argument.

    Callers must pass samples to SciPy in the order (treatment, control).
    """
    if sidedness is Sidedness.TWO_SIDED:
        return "two-sided"
    if sidedness is Sidedness.GREATER:
        return "greater"
    return "less"

"""Shared helpers for power calculations."""

import math

from scipy import stats

from experimentlab.contracts import Sidedness


def z_alpha(alpha: float, sidedness: Sidedness) -> float:
    """Critical value of the standard normal for the given test sidedness."""
    validate_probability("alpha", alpha)
    if sidedness is Sidedness.TWO_SIDED:
        return float(stats.norm.ppf(1.0 - alpha / 2.0))
    return float(stats.norm.ppf(1.0 - alpha))


def z_beta(power: float) -> float:
    validate_probability("power", power)
    return float(stats.norm.ppf(power))


def validate_probability(name: str, value: float) -> None:
    if not (0.0 < value < 1.0) or math.isnan(value):
        raise ValueError(f"{name} must be in (0, 1), got {value}")


def validate_positive(name: str, value: float) -> None:
    if not value > 0.0 or math.isinf(value):
        raise ValueError(f"{name} must be a finite positive number, got {value}")


def ceil_int(x: float) -> int:
    """Ceiling that is robust to floating-point noise (e.g. 100.0000000001 -> 100)."""
    r = round(x)
    if abs(x - r) < 1e-9:
        return int(r)
    return math.ceil(x)


def adjusted_alpha(alpha: float, n_comparisons: int, strategy: str) -> float:
    """Per-comparison alpha used for sizing.

    Bonferroni and Holm share the same first-step threshold alpha/m, so sizing with
    alpha/m guarantees the planned power for each comparison under either procedure
    (conservative for Holm). ``none`` keeps alpha unchanged (no FWER control).
    """
    if n_comparisons < 1:
        raise ValueError("n_comparisons must be >= 1")
    strategy = strategy.lower()
    if strategy in {"bonferroni", "holm"}:
        return alpha / n_comparisons
    if strategy == "none":
        return alpha
    raise ValueError(f"unsupported strategy for sizing: {strategy!r} (use bonferroni, holm, none)")

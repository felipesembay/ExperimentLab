"""Experiment duration from traffic (docs/statistics/power-analysis.md §5)."""

import math

from experimentlab.contracts import DurationResult
from experimentlab.power._common import validate_positive


def experiment_duration(
    n_total: int, daily_eligible_traffic: float, exposure_fraction: float = 1.0
) -> DurationResult:
    """Days needed to accrue ``n_total`` units.

    Assumes each unit is counted once (new eligible units per day). Duration is a
    planning estimate, never a stopping rule.
    """
    if n_total < 1:
        raise ValueError("n_total must be >= 1")
    validate_positive("daily_eligible_traffic", daily_eligible_traffic)
    if not 0.0 < exposure_fraction <= 1.0:
        raise ValueError("exposure_fraction must be in (0, 1]")
    days = max(1, math.ceil(n_total / (daily_eligible_traffic * exposure_fraction)))
    weeks = math.ceil(days / 7) * 7
    warnings: list[str] = []
    if days < 7:
        warnings.append(
            "Duration under one week: results may not cover day-of-week effects; "
            "running full weeks is recommended."
        )
    return DurationResult(
        n_total=n_total,
        daily_eligible_traffic=daily_eligible_traffic,
        exposure_fraction=exposure_fraction,
        days=days,
        weeks_rounded_days=weeks,
        warnings=tuple(warnings),
    )

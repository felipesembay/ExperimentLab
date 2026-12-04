"""Multi-arm designs: m treatments compared with a shared control (spec §3)."""

import math

from experimentlab.contracts import Direction, PowerResult, Sidedness
from experimentlab.power.means import sample_size_two_means
from experimentlab.power.proportions import sample_size_two_proportions


def sqrt_m_allocation_ratio(n_treatments: int) -> float:
    """Heuristic allocation k = n_T / n_C = 1 / sqrt(m) (control larger than each arm).

    A common heuristic for many-to-one comparisons (Dunnett-type designs); it is a
    heuristic, not an optimality guarantee for every objective.
    """
    if n_treatments < 1:
        raise ValueError("n_treatments must be >= 1")
    return 1.0 / math.sqrt(n_treatments)


def sample_size_multi_arm_proportions(
    baseline: float,
    mde: float,
    n_treatments: int,
    *,
    relative: bool = False,
    direction: Direction = Direction.INCREASE,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    correction: str = "bonferroni",
    allocation_ratio: float = 1.0,
) -> PowerResult:
    """Per-arm sample size so that each treatment-vs-control comparison has ``power``."""
    return sample_size_two_proportions(
        baseline,
        mde,
        relative=relative,
        direction=direction,
        alpha=alpha,
        power=power,
        sidedness=sidedness,
        allocation_ratio=allocation_ratio,
        n_comparisons=n_treatments,
        correction=correction,
    )


def sample_size_multi_arm_means(
    mde: float,
    sd: float,
    n_treatments: int,
    *,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    correction: str = "bonferroni",
    allocation_ratio: float = 1.0,
) -> PowerResult:
    return sample_size_two_means(
        mde,
        sd,
        alpha=alpha,
        power=power,
        sidedness=sidedness,
        allocation_ratio=allocation_ratio,
        n_comparisons=n_treatments,
        correction=correction,
    )

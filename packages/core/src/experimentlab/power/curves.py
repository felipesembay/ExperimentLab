"""Series for power-analysis charts."""

from collections.abc import Sequence

from experimentlab.contracts import CurvePoint, CurveResult, Sidedness
from experimentlab.power.duration import experiment_duration
from experimentlab.power.means import power_two_means, sample_size_two_means
from experimentlab.power.proportions import power_two_proportions, sample_size_two_proportions


def sample_size_vs_mde_proportions(
    baseline: float,
    mdes: Sequence[float],
    *,
    relative: bool = False,
    alpha: float = 0.05,
    power: float = 0.8,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
) -> CurveResult:
    pts = tuple(
        CurvePoint(
            x=m,
            y=sample_size_two_proportions(
                baseline,
                m,
                relative=relative,
                alpha=alpha,
                power=power,
                sidedness=sidedness,
                allocation_ratio=allocation_ratio,
            ).n_total,
        )
        for m in mdes
    )
    return CurveResult(
        x_name="mde_relative" if relative else "mde_absolute", y_name="n_total", points=pts
    )


def power_vs_sample_size_proportions(
    baseline: float,
    mde: float,
    n_controls: Sequence[int],
    *,
    relative: bool = False,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
) -> CurveResult:
    pts = tuple(
        CurvePoint(
            x=n,
            y=power_two_proportions(
                baseline,
                mde,
                n,
                relative=relative,
                alpha=alpha,
                sidedness=sidedness,
                allocation_ratio=allocation_ratio,
            ),
        )
        for n in n_controls
    )
    return CurveResult(x_name="n_control", y_name="power", points=pts)


def power_vs_effect_means(
    sd: float,
    n_control: int,
    effects: Sequence[float],
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    allocation_ratio: float = 1.0,
) -> CurveResult:
    pts = tuple(
        CurvePoint(
            x=e,
            y=power_two_means(
                e,
                sd,
                n_control,
                alpha=alpha,
                sidedness=sidedness,
                allocation_ratio=allocation_ratio,
            ),
        )
        for e in effects
    )
    return CurveResult(x_name="mde_absolute", y_name="power", points=pts)


def sample_size_vs_mde_means(
    sd: float,
    mdes: Sequence[float],
    *,
    alpha: float = 0.05,
    power: float = 0.8,
    allocation_ratio: float = 1.0,
) -> CurveResult:
    pts = tuple(
        CurvePoint(
            x=m,
            y=sample_size_two_means(
                m, sd, alpha=alpha, power=power, allocation_ratio=allocation_ratio
            ).n_total,
        )
        for m in mdes
    )
    return CurveResult(x_name="mde_absolute", y_name="n_total", points=pts)


def duration_vs_traffic(
    n_total: int, daily_traffic: Sequence[float], exposure_fraction: float = 1.0
) -> CurveResult:
    pts = tuple(
        CurvePoint(x=t, y=experiment_duration(n_total, t, exposure_fraction).days)
        for t in daily_traffic
    )
    return CurveResult(x_name="daily_eligible_traffic", y_name="days", points=pts)

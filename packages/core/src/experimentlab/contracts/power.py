"""Power analysis result contract."""

from pydantic import Field

from experimentlab.contracts._base import FrozenModel
from experimentlab.contracts.enums import Sidedness


class PowerResult(FrozenModel):
    method: str
    metric_type: str
    sidedness: Sidedness
    alpha: float = Field(gt=0.0, lt=1.0)
    alpha_per_comparison: float = Field(gt=0.0, lt=1.0)
    power: float = Field(gt=0.0, lt=1.0)
    baseline: float | None = None
    mde_absolute: float
    mde_relative: float | None = None
    allocation_ratio: float = Field(gt=0.0, description="n_treatment / n_control")
    n_control: int = Field(ge=1)
    n_treatment: int = Field(ge=1, description="per treatment arm")
    n_arms: int = Field(default=2, ge=2)
    n_total: int = Field(ge=2)
    design_effect: float = Field(default=1.0, ge=1.0)
    clusters_control: int | None = Field(default=None, ge=1)
    clusters_treatment: int | None = Field(default=None, ge=1, description="per treatment arm")
    assumptions: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    formula_reference: str = "docs/statistics/power-analysis.md"


class DurationResult(FrozenModel):
    n_total: int = Field(ge=1)
    daily_eligible_traffic: float = Field(gt=0.0)
    exposure_fraction: float = Field(gt=0.0, le=1.0)
    days: int = Field(ge=1)
    weeks_rounded_days: int = Field(ge=7)
    warnings: tuple[str, ...] = ()


class CurvePoint(FrozenModel):
    x: float
    y: float


class CurveResult(FrozenModel):
    x_name: str
    y_name: str
    points: tuple[CurvePoint, ...]

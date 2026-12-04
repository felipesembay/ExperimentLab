"""Bounded prospective design inputs and typed engine-result envelopes."""

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from experimentlab.contracts import CurveResult, Direction, DurationResult, PowerResult, Sidedness

Positive = Annotated[float, Field(strict=True, ge=1e-12, le=1e12, allow_inf_nan=False)]
Probability = Annotated[float, Field(strict=True, gt=0, lt=1, allow_inf_nan=False)]
Count = Annotated[int, Field(strict=True, ge=2, le=10000000)]
MAX_UNITS = 100000000


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Effect(Input):
    type: Literal["absolute", "relative"] = "absolute"
    value: Positive


class Cluster(Input):
    mean_cluster_size: Annotated[float, Field(strict=True, ge=1, le=1000000, allow_inf_nan=False)]
    icc: Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)]
    cv_cluster_size: Annotated[float, Field(strict=True, ge=0, le=5, allow_inf_nan=False)] = 0.0


class Design(Input):
    solve_for: Literal["n", "power", "mde"] = "n"
    mde: Effect | None = None
    n_control: Count | None = None
    power: Annotated[float, Field(strict=True, ge=0.5, le=0.999, allow_inf_nan=False)] | None = None
    alpha: Annotated[float, Field(strict=True, ge=1e-6, le=0.2, allow_inf_nan=False)] = 0.05
    sidedness: Sidedness = Sidedness.TWO_SIDED
    direction: Direction = Direction.INCREASE
    allocation_ratio: Annotated[float, Field(strict=True, ge=0.05, le=20, allow_inf_nan=False)] = (
        1.0
    )
    cluster: Cluster | None = None

    @model_validator(mode="after")
    def chosen_unknown(self) -> "Design":
        if (self.sidedness == Sidedness.GREATER and self.direction != Direction.INCREASE) or (
            self.sidedness == Sidedness.LESS and self.direction != Direction.DECREASE
        ):
            raise ValueError("One-sided hypothesis must match the declared effect direction")
        if (self.mde is None) != (self.solve_for == "mde"):
            raise ValueError("Supply MDE exactly when it is a known design input")
        if (self.n_control is None) != (self.solve_for == "n"):
            raise ValueError("Supply planned n_control exactly when sample size is known")
        if self.solve_for == "power" and self.power is not None:
            raise ValueError("Do not supply the unknown power")
        if self.cluster is not None and self.solve_for != "n":
            raise ValueError("Cluster inflation is only supported for sample-size planning")
        if self.n_control is not None and (
            self.n_control * self.allocation_ratio < 2
            or self.n_control * (1 + self.allocation_ratio) > MAX_UNITS
        ):
            raise ValueError("Planned arm counts are outside API limits")
        return self

    @property
    def target_power(self) -> float:
        return self.power if self.power is not None else 0.8


class Proportions(Design):
    metric_type: Literal["binary"] = "binary"
    baseline: Probability

    @model_validator(mode="after")
    def valid_effect(self) -> "Proportions":
        if self.mde is not None:
            delta = (
                self.mde.value * self.baseline if self.mde.type == "relative" else self.mde.value
            )
            treatment = (
                self.baseline + delta
                if self.direction == Direction.INCREASE
                else self.baseline - delta
            )
            if delta < 1e-6 or not 0 < treatment < 1:
                raise ValueError("Effect is outside the supported prospective binary range")
        return self


class Means(Design):
    metric_type: Literal["continuous"] = "continuous"
    sd_control: Positive
    sd_treatment: Positive | None = None
    baseline_mean: Positive | None = None
    equal_variances: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def supported_scale(self) -> "Means":
        if self.equal_variances and self.sd_treatment not in (None, self.sd_control):
            raise ValueError("Equal-variance planning requires equal supplied standard deviations")
        if self.mde is not None and self.mde.type == "relative" and self.baseline_mean is None:
            raise ValueError("Relative mean MDE needs a positive historical baseline")
        if (
            self.solve_for == "n"
            and self.absolute_effect / max(self.sd_control, self.sd_treatment or self.sd_control)
            < 0.001
        ):
            raise ValueError("Standardized effect is outside synchronous API planning limits")
        return self

    @property
    def absolute_effect(self) -> float:
        assert self.mde is not None
        return (
            self.mde.value * (self.baseline_mean or 1.0)
            if self.mde.type == "relative"
            else self.mde.value
        )


TwoArm = Annotated[Proportions | Means, Field(discriminator="metric_type")]


class MultiArm(Input):
    design: TwoArm
    n_treatments: Annotated[int, Field(strict=True, ge=2, le=32)]
    correction: Literal["bonferroni", "holm"] = "bonferroni"
    sqrt_m_allocation: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def sizing_only(self) -> "MultiArm":
        if self.design.solve_for != "n":
            raise ValueError("Multi-arm endpoint sizes a declared design")
        if self.sqrt_m_allocation and self.design.allocation_ratio != 1:
            raise ValueError("Choose the heuristic or an explicit allocation ratio")
        return self


class Duration(Input):
    n_total: Annotated[int, Field(strict=True, ge=1, le=MAX_UNITS)]
    daily_eligible_traffic: Positive
    exposure_fraction: Annotated[float, Field(strict=True, ge=1e-6, le=1, allow_inf_nan=False)] = (
        1.0
    )


class DesignCurve(Input):
    kind: Literal["sample_size_vs_mde", "power_vs_sample_size", "power_vs_effect"]
    design: TwoArm
    values: Annotated[
        tuple[Annotated[float, Field(strict=True, allow_inf_nan=False)], ...],
        Field(min_length=1, max_length=50),
    ]

    @model_validator(mode="after")
    def compatible_axis(self) -> "DesignCurve":
        expected = "n" if self.kind == "sample_size_vs_mde" else "power"
        if self.design.solve_for != expected:
            raise ValueError("Curve kind must match the design solve_for")
        if any(v <= 0 or v > 1e12 or not math.isfinite(v) for v in self.values):
            raise ValueError("Curve values must be finite positive design inputs")
        if self.kind == "power_vs_sample_size" and any(
            v != int(v) or v > 10000000 for v in self.values
        ):
            raise ValueError("Sample-size axis requires bounded integer counts")
        return self


class DurationCurve(Input):
    kind: Literal["duration_vs_traffic"]
    design: Duration
    values: Annotated[tuple[Positive, ...], Field(min_length=1, max_length=50)]


Curve = Annotated[DesignCurve | DurationCurve, Field(discriminator="kind")]


class FixedDesignResult(Input):
    kind: Literal["power", "mde"]
    method: str
    metric_type: Literal["binary", "continuous"]
    sidedness: Sidedness
    direction: Direction
    alpha: float
    power: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    n_control: int
    n_treatment: float
    n_total: float
    allocation_ratio: float
    mde_absolute: float
    mde_relative: float | None
    assumptions: tuple[str, ...]
    warnings: tuple[str, ...]
    formula_reference: str = "docs/statistics/power-analysis.md"


class Calculation(Input):
    purpose: Literal["prospective"] = "prospective"
    solve_for: Literal["n", "power", "mde", "duration"]
    direction: Direction | None = None
    engine_version: str
    result: PowerResult | FixedDesignResult | DurationResult


class CurveCalculation(Input):
    purpose: Literal["prospective"] = "prospective"
    engine_version: str
    curve: CurveResult
    calculations: tuple[Calculation, ...]

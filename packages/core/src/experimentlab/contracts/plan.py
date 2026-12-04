"""Experiment plan and metric specification contracts (PROJECT_SPEC §6.1–6.2)."""

from datetime import date

from pydantic import Field, model_validator

from experimentlab.contracts._base import FrozenModel
from experimentlab.contracts.enums import Direction, MDEType, MetricType, Sidedness


class MetricSpec(FrozenModel):
    key: str = Field(min_length=1)
    name: str
    type: MetricType
    direction: Direction = Direction.INCREASE
    column: str | None = None
    numerator: str | None = None
    denominator: str | None = None
    unit: str | None = None
    is_guardrail: bool = False
    tolerance: float | None = Field(
        default=None, description="Guardrail: maximum acceptable harm (absolute)."
    )

    @model_validator(mode="after")
    def _columns(self) -> "MetricSpec":
        if self.type is MetricType.RATIO:
            if not (self.numerator and self.denominator):
                raise ValueError("ratio metrics require numerator and denominator")
        elif self.column is None:
            raise ValueError("non-ratio metrics require column")
        return self


class Arm(FrozenModel):
    key: str = Field(min_length=1)
    name: str
    is_control: bool = False
    allocation: float = Field(gt=0.0, le=1.0)


class MDE(FrozenModel):
    type: MDEType
    value: float = Field(gt=0.0)


class ExperimentPlan(FrozenModel):
    name: str = Field(min_length=1)
    description: str = ""
    business_objective: str = ""
    hypothesis_null: str
    hypothesis_alternative: str
    arms: tuple[Arm, ...] = Field(min_length=2)
    randomization_unit: str
    analysis_unit: str
    target_population: str = ""
    inclusion_criteria: tuple[str, ...] = ()
    exclusion_criteria: tuple[str, ...] = ()
    primary_metric: MetricSpec
    secondary_metrics: tuple[MetricSpec, ...] = ()
    guardrail_metrics: tuple[MetricSpec, ...] = ()
    baseline: float | None = None
    mde: MDE
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    power: float = Field(default=0.8, gt=0.0, lt=1.0)
    sidedness: Sidedness = Sidedness.TWO_SIDED
    start_date: date | None = None
    planned_duration_days: int | None = Field(default=None, gt=0)
    stopping_rules: str = ""
    analysis_method: str
    multiple_comparison_strategy: str = "holm"

    @model_validator(mode="after")
    def _arms(self) -> "ExperimentPlan":
        controls = [a for a in self.arms if a.is_control]
        if len(controls) != 1:
            raise ValueError("exactly one control arm is required")
        keys = [a.key for a in self.arms]
        if len(set(keys)) != len(keys):
            raise ValueError("arm keys must be unique")
        total = sum(a.allocation for a in self.arms)
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"arm allocations must sum to 1 (got {total})")
        if self.guardrail_metrics and any(not m.is_guardrail for m in self.guardrail_metrics):
            raise ValueError("guardrail_metrics entries must have is_guardrail=True")
        return self

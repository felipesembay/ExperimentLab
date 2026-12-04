"""AnalysisResult contract (PROJECT_SPEC §6.4)."""

from datetime import UTC, datetime

from pydantic import Field, model_validator

from experimentlab.contracts._base import FrozenModel
from experimentlab.contracts.enums import (
    AssumptionStatus,
    PracticalSignificance,
    Severity,
    Sidedness,
)

SCHEMA_VERSION = "1.0"


class MethodInfo(FrozenModel):
    id: str
    name: str
    version: str = "1.0"
    reference_implementation: str | None = None


class Hypotheses(FrozenModel):
    null: str
    alternative: str
    sidedness: Sidedness


class Assumption(FrozenModel):
    id: str
    description: str
    status: AssumptionStatus = AssumptionStatus.ASSUMED
    evidence: str | None = None


class ArmSummary(FrozenModel):
    key: str
    n: int = Field(ge=0)
    mean: float | None = None
    sd: float | None = None
    successes: int | None = Field(default=None, ge=0)
    median: float | None = None


class Statistic(FrozenModel):
    name: str
    value: float
    df: float | None = None


class ConfidenceInterval(FrozenModel):
    level: float = Field(gt=0.0, lt=1.0)
    lower: float | None
    upper: float | None
    method: str

    @model_validator(mode="after")
    def _ordered(self) -> "ConfidenceInterval":
        if self.lower is not None and self.upper is not None and self.lower > self.upper:
            raise ValueError("CI lower bound exceeds upper bound")
        return self


class EffectSize(FrozenModel):
    name: str
    value: float | None
    ci: ConfidenceInterval | None = None
    description: str | None = None


class LiftEstimate(FrozenModel):
    estimate: float | None
    ci: ConfidenceInterval | None = None


class Lift(FrozenModel):
    """Absolute lift = theta_T - theta_C; relative lift = theta_T / theta_C - 1."""

    absolute: LiftEstimate
    relative: LiftEstimate


class Diagnostic(FrozenModel):
    id: str
    message: str
    severity: Severity = Severity.INFO
    value: float | None = None


class Interpretation(FrozenModel):
    statistical: str
    business: str | None = None
    locale: str = "en"


class Provenance(FrozenModel):
    engine_version: str
    seed: int | None = None
    computed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    params: dict[str, object] = Field(default_factory=dict)


class AnalysisResult(FrozenModel):
    schema_version: str = SCHEMA_VERSION
    method: MethodInfo
    estimand: str
    hypotheses: Hypotheses
    assumptions: tuple[Assumption, ...] = ()
    arms: tuple[ArmSummary, ...]
    statistic: Statistic | None = None
    p_value: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_interval: ConfidenceInterval | None = None
    effect_size: EffectSize | None = None
    lift: Lift | None = None
    practical_significance: PracticalSignificance = PracticalSignificance.NOT_ASSESSED
    diagnostics: tuple[Diagnostic, ...] = ()
    warnings: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    interpretation: Interpretation | None = None
    extra: dict[str, object] = Field(
        default_factory=dict,
        description="Method-specific outputs (e.g. odds ratio table) not covered by core fields.",
    )
    provenance: Provenance

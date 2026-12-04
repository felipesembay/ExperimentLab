"""Configuration for the data-quality suite (docs/statistics/data-quality.md)."""

from dataclasses import dataclass, field
from datetime import datetime

from experimentlab.contracts import MetricType


@dataclass(frozen=True)
class OutcomeSpec:
    column: str
    type: MetricType
    non_negative: bool = False


@dataclass(frozen=True)
class Thresholds:
    outcome_missing_warning: float = 0.05
    outcome_missing_critical: float = 0.20
    duplicate_units_warning: float = 0.001
    multi_assignment_critical: float = 0.01
    inconsistency_critical: float = 0.01
    srm_p_value: float = 0.001
    smd_warning: float = 0.10
    smd_critical: float = 0.25
    temporal_warning: float = 0.01
    outlier_robust_z: float = 5.0
    outlier_tolerance: float | None = None


@dataclass(frozen=True)
class QualityConfig:
    """Column roles and declared design facts needed by the checks.

    Only ``treatment`` and ``arms`` are mandatory; checks whose inputs are absent are
    skipped and reported, never silently passed.
    """

    treatment: str
    arms: tuple[str, ...]
    control: str
    outcomes: tuple[OutcomeSpec, ...] = ()
    user_id: str | None = None
    expected_allocation: dict[str, float] | None = None
    covariates: tuple[str, ...] = ()  # must be pre-treatment
    timestamp: str | None = None
    window: tuple[datetime, datetime] | None = None
    consistency_column: str | None = None
    consistency_map: dict[str, object] | None = None  # arm -> expected value
    one_row_per_unit: bool = True
    randomization_unit: str | None = None
    analysis_unit: str | None = None
    cluster_id: str | None = None
    thresholds: Thresholds = field(default_factory=Thresholds)

    def __post_init__(self) -> None:
        if self.control not in self.arms:
            raise ValueError("control must be one of arms")
        if len(set(self.arms)) != len(self.arms) or len(self.arms) < 2:
            raise ValueError("arms must contain at least two unique labels")
        if self.expected_allocation is not None:
            if set(self.expected_allocation) != set(self.arms):
                raise ValueError("expected_allocation keys must equal arms")
            total = sum(self.expected_allocation.values())
            if abs(total - 1.0) > 1e-6 or min(self.expected_allocation.values()) <= 0:
                raise ValueError("expected_allocation must be positive and sum to 1")
        if (self.consistency_column is None) != (self.consistency_map is None):
            raise ValueError("consistency_column and consistency_map must be given together")

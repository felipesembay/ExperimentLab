"""Validated run requests and immutable statistical execution envelopes."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from experimentlab.contracts import AnalysisResult, MultipleComparisonResult, QualityReport

Method = Literal[
    "two_proportion_ztest",
    "fisher_exact",
    "chi_square",
    "logistic_regression",
    "welch_t",
    "student_t",
    "mann_whitney_u",
    "bootstrap_ci",
    "permutation_test",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class MetricAnalysis(Contract):
    metric_key: str = Field(min_length=1, max_length=128)
    method: Method
    ci_method: Literal["newcombe", "wald"] = "newcombe"
    bootstrap_method: Literal["BCa", "percentile"] = "BCa"
    n_resamples: int = Field(default=10000, ge=1000, le=20000, strict=True)


class RunRequest(Contract):
    run_type: Literal["quality", "frequentist"]
    plan_version_id: UUID
    dataset_version_id: UUID
    mapping_id: UUID
    analyses: tuple[MetricAnalysis, ...] | None = Field(default=None, min_length=1, max_length=16)
    alpha: float | None = Field(default=None, ge=1e-6, le=0.2, allow_inf_nan=False, strict=True)
    seed: int = Field(default=0, ge=0, le=2**63 - 1, strict=True)
    confirmatory_requested: bool = Field(default=True, strict=True)
    pre_treatment_covariates: tuple[str, ...] = Field(default=(), max_length=16)
    locale: Literal["en", "pt-BR"] = "en"

    @model_validator(mode="after")
    def distinct_metrics(self) -> "RunRequest":
        if self.analyses and len({a.metric_key for a in self.analyses}) != len(self.analyses):
            raise ValueError("Each metric must be declared once per run")
        if len(set(self.pre_treatment_covariates)) != len(self.pre_treatment_covariates):
            raise ValueError("Covariates must be distinct")
        if self.run_type == "quality" and self.analyses is not None:
            raise ValueError("Quality runs do not select statistical analyses")
        return self


class Comparison(Contract):
    metric_key: str
    role: Literal["primary", "secondary", "guardrail"]
    treatment: str
    result: AnalysisResult | None
    error: Literal["invalid_metric_data", "method_not_applicable"] | None = None
    missing_outcomes_excluded: int = 0


class Execution(Contract):
    schema_version: Literal["1.0"] = "1.0"
    run_id: UUID
    run_type: Literal["quality", "frequentist"]
    classification: Literal["synthetic", "experimental", "observational"]
    quality: QualityReport
    comparisons: tuple[Comparison, ...] = ()
    families: dict[str, MultipleComparisonResult] = Field(default_factory=dict)
    confirmatory: bool
    not_confirmatory_reasons: tuple[str, ...]
    provenance: dict[str, Any]
    warnings: tuple[str, ...] = ()


class RunView(Contract):
    classification: Literal["synthetic", "experimental", "observational"]
    parameters: RunRequest
    analyses: tuple[MetricAnalysis, ...]
    id: UUID
    experiment_id: UUID
    plan_version_id: UUID
    dataset_version_id: UUID
    mapping_id: UUID
    job_id: UUID | None
    run_type: str
    method: str
    seed: int | None
    engine_version: str
    git_sha: str
    lock_hash: str
    status: str
    confirmatory: bool
    warnings: list[str]
    duration_ms: int | None
    result: Execution | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    error_code: str | None = None

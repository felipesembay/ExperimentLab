"""Data-quality contracts (PROJECT_SPEC §6.5)."""

from pydantic import Field

from experimentlab.contracts._base import FrozenModel
from experimentlab.contracts.enums import CheckStatus, QualityStatus, Severity


class CheckResult(FrozenModel):
    id: str
    name: str
    status: CheckStatus
    severity: Severity
    message: str
    evidence: dict[str, object] = Field(default_factory=dict)
    required: bool = Field(
        default=False,
        description="If True and SKIPPED, the overall status becomes insufficient_information.",
    )
    reference: str | None = None


class QualityReport(FrozenModel):
    overall_status: QualityStatus
    checks: tuple[CheckResult, ...]
    blocks_confirmatory: bool
    summary: str

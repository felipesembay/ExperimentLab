"""Run the quality suite and derive the overall status (FR-DQ-02)."""

from collections.abc import Iterable

import pandas as pd

from experimentlab.contracts import CheckResult, CheckStatus, QualityReport, QualityStatus, Severity
from experimentlab.quality.checks import ALL_CHECKS, validate_columns
from experimentlab.quality.config import QualityConfig


def overall_status(checks: Iterable[CheckResult]) -> QualityStatus:
    """critical → invalid; warning → warning; required skipped → insufficient; else valid."""
    checks = list(checks)
    failed = [c for c in checks if c.status is CheckStatus.FAIL]
    if any(c.severity is Severity.CRITICAL for c in failed):
        return QualityStatus.INVALID
    if any(c.severity is Severity.WARNING for c in failed):
        return QualityStatus.WARNING
    if any(c.status is CheckStatus.SKIPPED and c.required for c in checks):
        return QualityStatus.INSUFFICIENT_INFORMATION
    return QualityStatus.VALID


_SUMMARY = {
    QualityStatus.VALID: (
        "No problems detected by the configured checks. Passing checks do not prove "
        "the experiment was run correctly."
    ),
    QualityStatus.WARNING: "Problems detected that require review before drawing conclusions.",
    QualityStatus.INVALID: "Critical problems detected: confirmatory conclusions are blocked until "
    "they are resolved.",
    QualityStatus.INSUFFICIENT_INFORMATION: "Required checks could not run because design "
    "information is missing (e.g. expected allocation).",
}


def run_quality_checks(df: pd.DataFrame, config: QualityConfig) -> QualityReport:
    validate_columns(df, config)
    checks = tuple(check(df, config) for check in ALL_CHECKS)
    status = overall_status(checks)
    return QualityReport(
        overall_status=status,
        checks=checks,
        blocks_confirmatory=status is QualityStatus.INVALID,
        summary=_SUMMARY[status],
    )

"""Enumerations used across contracts."""

from enum import StrEnum


class Sidedness(StrEnum):
    TWO_SIDED = "two-sided"
    GREATER = "greater"  # H1: theta_T - theta_C > 0
    LESS = "less"  # H1: theta_T - theta_C < 0


class MetricType(StrEnum):
    BINARY = "binary"
    CONTINUOUS = "continuous"
    COUNT = "count"
    RATIO = "ratio"


class Direction(StrEnum):
    INCREASE = "increase"
    DECREASE = "decrease"


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class CheckStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    SKIPPED = "skipped"


class QualityStatus(StrEnum):
    VALID = "valid"
    WARNING = "warning"
    INVALID = "invalid"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class PracticalSignificance(StrEnum):
    SIGNIFICANT_AND_PRACTICAL = "significant_and_practical"
    SIGNIFICANT_PRACTICAL_UNCERTAIN = "significant_practical_uncertain"
    SIGNIFICANT_NOT_PRACTICAL = "significant_not_practical"
    NO_PRACTICAL_EFFECT_SUPPORTED = "no_practical_effect_supported"
    INCONCLUSIVE = "inconclusive"
    NOT_ASSESSED = "not_assessed"  # no practical threshold supplied


class MDEType(StrEnum):
    ABSOLUTE = "absolute"
    RELATIVE = "relative"


class AssumptionStatus(StrEnum):
    ASSUMED = "assumed"  # cannot be checked from the data (e.g. independence)
    SATISFIED = "satisfied"  # a diagnostic was run and did not flag a problem
    VIOLATED = "violated"
    UNCERTAIN = "uncertain"

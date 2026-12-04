"""Tests and interval estimates for two independent proportions.

Spec: docs/statistics/frequentist-mvp.md (binary metrics). Differences are
treatment − control. Inputs are counts so the functions work on any data source.
"""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats

from experimentlab.contracts import (
    AnalysisResult,
    ArmSummary,
    Assumption,
    AssumptionStatus,
    ConfidenceInterval,
    Diagnostic,
    EffectSize,
    Lift,
    LiftEstimate,
    MethodInfo,
    Severity,
    Sidedness,
    Statistic,
)
from experimentlab.stats._common import (
    classify_practical,
    hypotheses,
    normal_ci,
    normal_p_value,
    provenance,
    scipy_alternative,
    transform_ci,
    validate_alpha,
)

MIN_EXPECTED = 10


@dataclass(frozen=True, slots=True)
class BinaryArm:
    """Successes and trials of one arm."""

    key: str
    successes: int
    n: int

    def __post_init__(self) -> None:
        if self.n < 1:
            raise ValueError(f"arm {self.key!r}: n must be >= 1")
        if not 0 <= self.successes <= self.n:
            raise ValueError(f"arm {self.key!r}: successes must be in [0, n]")

    @property
    def p(self) -> float:
        return self.successes / self.n


def binary_counts(
    outcome: ArrayLike, treatment: ArrayLike, control_label: object, treatment_label: object
) -> tuple[BinaryArm, BinaryArm]:
    """Aggregate unit-level binary outcomes into per-arm counts.

    Missing outcomes (NaN) are excluded; the caller's data-quality step must report them.
    """
    y = np.asarray(outcome, dtype=float)
    t = np.asarray(treatment, dtype=object)
    if y.shape != t.shape:
        raise ValueError("outcome and treatment must have the same length")
    finite = ~np.isnan(y)
    if not np.all(np.isin(y[finite], (0.0, 1.0))):
        raise ValueError("binary outcome must contain only 0/1 (or NaN)")
    arms = []
    for label in (control_label, treatment_label):
        mask = (t == label) & finite
        arms.append(BinaryArm(key=str(label), successes=int(y[mask].sum()), n=int(mask.sum())))
    return arms[0], arms[1]


def wilson_interval(successes: int, n: int, alpha: float) -> tuple[float, float]:
    """Wilson score interval for a single proportion."""
    z = float(stats.norm.ppf(1.0 - alpha / 2.0))
    p = successes / n
    denom = 1.0 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def newcombe_interval(
    control: BinaryArm, treatment: BinaryArm, alpha: float
) -> tuple[float, float]:
    """Newcombe (1998) hybrid score interval for p_T − p_C (method 10)."""
    l1, u1 = wilson_interval(treatment.successes, treatment.n, alpha)
    l2, u2 = wilson_interval(control.successes, control.n, alpha)
    p1, p2 = treatment.p, control.p
    d = p1 - p2
    lower = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return lower, upper


def _diff_ci(
    control: BinaryArm,
    treatment: BinaryArm,
    alpha: float,
    sidedness: Sidedness,
    method: str,
) -> ConfidenceInterval:
    d = treatment.p - control.p
    if method == "wald":
        se = math.sqrt(
            control.p * (1 - control.p) / control.n + treatment.p * (1 - treatment.p) / treatment.n
        )
        return normal_ci(d, se, alpha, sidedness, "wald_unpooled")
    if method == "newcombe":
        if sidedness is Sidedness.TWO_SIDED:
            lo, hi = newcombe_interval(control, treatment, alpha)
            return ConfidenceInterval(
                level=1 - alpha, lower=lo, upper=hi, method="newcombe_hybrid_score"
            )
        lo, hi = newcombe_interval(control, treatment, 2 * alpha)
        if sidedness is Sidedness.GREATER:
            return ConfidenceInterval(
                level=1 - alpha, lower=lo, upper=None, method="newcombe_hybrid_score"
            )
        return ConfidenceInterval(
            level=1 - alpha, lower=None, upper=hi, method="newcombe_hybrid_score"
        )
    raise ValueError(f"unknown ci_method {method!r} (use 'wald' or 'newcombe')")


def relative_risk_ci(
    control: BinaryArm, treatment: BinaryArm, alpha: float, sidedness: Sidedness
) -> ConfidenceInterval | None:
    """CI for RR = p_T / p_C via the delta method on log RR. None if a count is zero."""
    if control.successes == 0 or treatment.successes == 0:
        return None
    log_rr = math.log(treatment.p / control.p)
    se = math.sqrt((1 - treatment.p) / treatment.successes + (1 - control.p) / control.successes)
    log_ci = normal_ci(log_rr, se, alpha, sidedness, "log_delta")
    return transform_ci(log_ci, math.exp, "log_delta")


def odds_ratio_woolf(
    control: BinaryArm, treatment: BinaryArm, alpha: float
) -> tuple[float, ConfidenceInterval, bool]:
    """Sample odds ratio with Woolf (log) CI; Haldane +0.5 correction if any cell is zero."""
    a: float = treatment.successes
    b: float = treatment.n - treatment.successes
    c: float = control.successes
    d: float = control.n - control.successes
    corrected = min(a, b, c, d) == 0
    if corrected:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    log_or = math.log((a * d) / (b * c))
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    ci = transform_ci(
        normal_ci(log_or, se, alpha, Sidedness.TWO_SIDED, "woolf"), math.exp, "woolf_log"
    )
    return math.exp(log_or), ci, corrected


def cohens_h(p_control: float, p_treatment: float) -> float:
    return 2.0 * math.asin(math.sqrt(p_treatment)) - 2.0 * math.asin(math.sqrt(p_control))


def _assumptions(control: BinaryArm, treatment: BinaryArm) -> tuple[Assumption, ...]:
    expected = min(
        control.successes,
        control.n - control.successes,
        treatment.successes,
        treatment.n - treatment.successes,
    )
    return (
        Assumption(
            id="independence",
            description="Units are independent and randomized at the unit of analysis.",
        ),
        Assumption(
            id="large_sample",
            description=(
                f"At least {MIN_EXPECTED} successes and failures per arm "
                "for the normal approximation."
            ),
            status=AssumptionStatus.SATISFIED
            if expected >= MIN_EXPECTED
            else AssumptionStatus.VIOLATED,
            evidence=f"minimum cell count = {expected}",
        ),
    )


def _lift(
    control: BinaryArm,
    treatment: BinaryArm,
    diff_ci: ConfidenceInterval,
    alpha: float,
    sidedness: Sidedness,
) -> tuple[Lift, list[str]]:
    warnings: list[str] = []
    rel_est: float | None = None
    rel_ci: ConfidenceInterval | None = None
    if control.successes == 0:
        warnings.append("Control has zero successes: relative lift is undefined.")
    else:
        rel_est = treatment.p / control.p - 1.0
        rr_ci = relative_risk_ci(control, treatment, alpha, sidedness)
        if rr_ci is None:
            warnings.append("Zero successes in an arm: relative-lift CI not computed.")
        else:
            rel_ci = transform_ci(rr_ci, lambda v: v - 1.0, "log_ratio_delta")
    return (
        Lift(
            absolute=LiftEstimate(estimate=treatment.p - control.p, ci=diff_ci),
            relative=LiftEstimate(estimate=rel_est, ci=rel_ci),
        ),
        warnings,
    )


def _arm_summaries(control: BinaryArm, treatment: BinaryArm) -> tuple[ArmSummary, ArmSummary]:
    return (
        ArmSummary(key=control.key, n=control.n, successes=control.successes, mean=control.p),
        ArmSummary(
            key=treatment.key, n=treatment.n, successes=treatment.successes, mean=treatment.p
        ),
    )


def _risk_extra(
    control: BinaryArm, treatment: BinaryArm, alpha: float
) -> tuple[dict[str, object], list[str]]:
    warnings: list[str] = []
    or_value, or_ci, corrected = odds_ratio_woolf(control, treatment, alpha)
    if corrected:
        warnings.append("Zero cell present: odds ratio uses the Haldane +0.5 correction.")
    rr_ci = relative_risk_ci(control, treatment, alpha, Sidedness.TWO_SIDED)
    rr = treatment.p / control.p if control.successes > 0 else None
    extra: dict[str, object] = {
        "risk_difference": treatment.p - control.p,
        "relative_risk": rr,
        "relative_risk_ci": None if rr_ci is None else [rr_ci.lower, rr_ci.upper],
        "odds_ratio": or_value,
        "odds_ratio_ci": [or_ci.lower, or_ci.upper],
        "odds_ratio_ci_method": or_ci.method,
    }
    return extra, warnings


def two_proportion_ztest(
    control: BinaryArm,
    treatment: BinaryArm,
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    ci_method: str = "wald",
    practical_threshold: float | None = None,
) -> AnalysisResult:
    """Two-proportion z-test (pooled SE under H0) with CI for the difference.

    ``ci_method``: ``wald`` (unpooled) or ``newcombe`` (hybrid score, better near 0/1).
    ``practical_threshold``: absolute difference considered practically relevant (MDE).
    """
    validate_alpha(alpha)
    d = treatment.p - control.p
    pooled = (control.successes + treatment.successes) / (control.n + treatment.n)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / control.n + 1 / treatment.n))
    warnings: list[str] = []
    diagnostics: list[Diagnostic] = []
    if se0 == 0.0:
        z = math.nan
        p_value: float | None = None
        warnings.append(
            "No variation in the outcome (all successes or all failures): test undefined."
        )
    else:
        z = d / se0
        p_value = normal_p_value(z, sidedness)
    ci = _diff_ci(control, treatment, alpha, sidedness, ci_method)
    lift, lift_warnings = _lift(control, treatment, ci, alpha, sidedness)
    warnings += lift_warnings
    assumptions = _assumptions(control, treatment)
    if assumptions[1].status is AssumptionStatus.VIOLATED:
        diagnostics.append(
            Diagnostic(
                id="small_counts",
                message=(
                    "Fewer than 10 successes or failures in an arm; consider Fisher's "
                    "exact test and the Newcombe interval."
                ),
                severity=Severity.WARNING,
            )
        )
    extra, risk_warnings = _risk_extra(control, treatment, alpha)
    warnings += risk_warnings
    return AnalysisResult(
        method=MethodInfo(
            id="two_proportion_ztest",
            name="Two-proportion z-test",
            reference_implementation="statsmodels.stats.proportion.proportions_ztest",
        ),
        estimand="Difference in proportions p_T − p_C (intention-to-treat)",
        hypotheses=hypotheses("p_T − p_C", sidedness),
        assumptions=assumptions,
        arms=_arm_summaries(control, treatment),
        statistic=Statistic(name="z", value=z),
        p_value=p_value,
        confidence_interval=ci,
        effect_size=EffectSize(
            name="cohens_h",
            value=cohens_h(control.p, treatment.p),
            description="2·asin√p_T − 2·asin√p_C",
        ),
        lift=lift,
        practical_significance=classify_practical(ci, d, practical_threshold),
        diagnostics=tuple(diagnostics),
        warnings=tuple(warnings),
        limitations=(
            "Normal approximation; inaccurate for small counts or proportions near 0 or 1.",
            "Valid only if the unit of randomization equals the unit of analysis.",
        ),
        extra=extra,
        provenance=provenance(
            {
                "alpha": alpha,
                "sidedness": sidedness.value,
                "ci_method": ci_method,
                "practical_threshold": practical_threshold,
            }
        ),
    )


def fisher_exact_test(
    control: BinaryArm,
    treatment: BinaryArm,
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
) -> AnalysisResult:
    """Fisher's exact test with conditional-MLE odds ratio and exact CI."""
    validate_alpha(alpha)
    table = np.array(
        [
            [treatment.successes, treatment.n - treatment.successes],
            [control.successes, control.n - control.successes],
        ]
    )
    alt = scipy_alternative(sidedness)
    res = stats.fisher_exact(table, alternative=alt)
    cond = stats.contingency.odds_ratio(table, kind="conditional")
    or_ci = cond.confidence_interval(confidence_level=1 - alpha, alternative=alt)
    lower = float(or_ci.low)
    upper = float(or_ci.high)
    ci = ConfidenceInterval(
        level=1 - alpha,
        lower=lower,
        upper=None if math.isinf(upper) else upper,
        method="conditional_exact",
    )
    diff_ci = newcombe_interval(control, treatment, alpha)
    abs_ci = ConfidenceInterval(
        level=1 - alpha, lower=diff_ci[0], upper=diff_ci[1], method="newcombe_hybrid_score"
    )
    lift, warnings = _lift(control, treatment, abs_ci, alpha, Sidedness.TWO_SIDED)
    return AnalysisResult(
        method=MethodInfo(
            id="fisher_exact",
            name="Fisher's exact test",
            reference_implementation="scipy.stats.fisher_exact",
        ),
        estimand="Odds ratio of success, treatment vs control (conditional MLE)",
        hypotheses=hypotheses("log OR", sidedness),
        assumptions=(
            Assumption(id="independence", description="Units are independent."),
            Assumption(
                id="fixed_margins",
                description="Inference conditions on both table margins (conservative otherwise).",
            ),
        ),
        arms=_arm_summaries(control, treatment),
        statistic=Statistic(name="sample_odds_ratio", value=float(res.statistic)),
        p_value=float(res.pvalue),
        confidence_interval=ci,
        effect_size=EffectSize(
            name="odds_ratio_conditional_mle", value=float(cond.statistic), ci=ci
        ),
        lift=lift,
        warnings=tuple(warnings),
        limitations=(
            "Conditional test; can be conservative for discrete data.",
            "Odds ratio differs from relative risk unless outcomes are rare.",
        ),
        provenance=provenance({"alpha": alpha, "sidedness": sidedness.value}),
    )


def chi_square_test(
    arms: tuple[BinaryArm, ...],
    *,
    correction: bool = False,
) -> AnalysisResult:
    """Pearson χ² test of independence between arm and binary outcome (2×k table)."""
    if len(arms) < 2:
        raise ValueError("at least two arms are required")
    table = np.array([[a.successes, a.n - a.successes] for a in arms])
    res = stats.chi2_contingency(table, correction=correction)
    n = int(table.sum())
    k = min(table.shape) - 1
    cramers_v = math.sqrt(float(res.statistic) / (n * k)) if n > 0 else math.nan
    min_expected = float(np.min(res.expected_freq))
    diagnostics = []
    warnings: list[str] = []
    if min_expected < 5:
        warnings.append("Some expected cell counts are below 5: χ² approximation unreliable.")
        diagnostics.append(
            Diagnostic(
                id="min_expected_count",
                message="Minimum expected count",
                value=min_expected,
                severity=Severity.WARNING,
            )
        )
    else:
        diagnostics.append(
            Diagnostic(
                id="min_expected_count", message="Minimum expected count", value=min_expected
            )
        )
    return AnalysisResult(
        method=MethodInfo(
            id="chi_square_independence",
            name="Pearson χ² test of independence" + (" (Yates)" if correction else ""),
            reference_implementation="scipy.stats.chi2_contingency",
        ),
        estimand="Association between arm and outcome (any difference among arm proportions)",
        hypotheses=hypotheses("max_j |p_j − p_1|", Sidedness.TWO_SIDED),
        assumptions=(
            Assumption(id="independence", description="Units are independent."),
            Assumption(
                id="expected_counts",
                description="Expected counts ≥ 5 in all cells.",
                status=AssumptionStatus.SATISFIED
                if min_expected >= 5
                else AssumptionStatus.VIOLATED,
            ),
        ),
        arms=tuple(ArmSummary(key=a.key, n=a.n, successes=a.successes, mean=a.p) for a in arms),
        statistic=Statistic(name="chi2", value=float(res.statistic), df=float(res.dof)),
        p_value=float(res.pvalue),
        effect_size=EffectSize(name="cramers_v", value=cramers_v),
        diagnostics=tuple(diagnostics),
        warnings=tuple(warnings),
        limitations=(
            "Omnibus test: does not say which arms differ; use pairwise comparisons with "
            "multiplicity correction.",
        ),
        provenance=provenance({"correction": correction}),
    )

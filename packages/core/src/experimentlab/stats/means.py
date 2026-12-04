"""Tests for the difference of two independent means.

Spec: docs/statistics/frequentist-mvp.md (continuous metrics). Welch is the default
because it does not assume equal variances; the choice is never made from a
normality or variance pre-test.
"""

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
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
from experimentlab.stats._arrays import clean_sample
from experimentlab.stats._common import (
    classify_practical,
    hypotheses,
    normal_ci,
    provenance,
    scipy_alternative,
    validate_alpha,
)

SKEW_WARNING = 2.0
SMALL_N = 30


def arm_summary(key: str, y: NDArray[np.float64]) -> ArmSummary:
    return ArmSummary(
        key=key,
        n=int(y.size),
        mean=float(y.mean()),
        sd=float(y.std(ddof=1)),
        median=float(np.median(y)),
    )


def cohens_d(y_c: NDArray[np.float64], y_t: NDArray[np.float64]) -> float:
    """Standardized mean difference with pooled SD: (ȳ_T − ȳ_C) / s_p."""
    n_c, n_t = y_c.size, y_t.size
    sp2 = ((n_c - 1) * y_c.var(ddof=1) + (n_t - 1) * y_t.var(ddof=1)) / (n_c + n_t - 2)
    if sp2 == 0:
        return math.nan
    return float((y_t.mean() - y_c.mean()) / math.sqrt(sp2))


def hedges_g(y_c: NDArray[np.float64], y_t: NDArray[np.float64]) -> float:
    """Cohen's d with the small-sample correction J = 1 − 3 / (4(n_C + n_T) − 9)."""
    n = y_c.size + y_t.size
    return cohens_d(y_c, y_t) * (1.0 - 3.0 / (4.0 * n - 9.0))


def relative_lift_delta(
    y_c: NDArray[np.float64],
    y_t: NDArray[np.float64],
    alpha: float,
    sidedness: Sidedness,
) -> tuple[float | None, ConfidenceInterval | None, list[str]]:
    """Relative lift ȳ_T/ȳ_C − 1 with a delta-method normal CI.

    Var(ȳ_T/ȳ_C) ≈ Var(ȳ_T)/ȳ_C² + ȳ_T² Var(ȳ_C)/ȳ_C⁴ (independent arms).
    Unreliable when ȳ_C is close to 0 relative to its standard error.
    """
    warnings: list[str] = []
    m_c, m_t = float(y_c.mean()), float(y_t.mean())
    if m_c == 0:
        return None, None, ["Control mean is zero: relative lift undefined."]
    v_c = float(y_c.var(ddof=1)) / y_c.size
    v_t = float(y_t.var(ddof=1)) / y_t.size
    ratio = m_t / m_c
    se = math.sqrt(v_t / m_c**2 + m_t**2 * v_c / m_c**4)
    if math.sqrt(v_c) / abs(m_c) > 0.1:
        warnings.append(
            "Control mean is imprecise (CV of the mean > 10 %): delta-method relative CI "
            "may be inaccurate; prefer the bootstrap."
        )
    ci = normal_ci(ratio - 1.0, se, alpha, sidedness, "delta_method")
    return ratio - 1.0, ci, warnings


def _diagnostics(y_c: NDArray[np.float64], y_t: NDArray[np.float64]) -> list[Diagnostic]:
    out = []
    for key, y in (("control", y_c), ("treatment", y_t)):
        skew = float(stats.skew(y)) if y.size > 2 and y.std() > 0 else 0.0
        sev = Severity.WARNING if abs(skew) > SKEW_WARNING and y.size < 1000 else Severity.INFO
        out.append(
            Diagnostic(
                id=f"skewness_{key}", message=f"Sample skewness ({key})", value=skew, severity=sev
            )
        )
    sd_ratio = float(y_t.std(ddof=1) / y_c.std(ddof=1)) if y_c.std(ddof=1) > 0 else math.nan
    out.append(Diagnostic(id="sd_ratio", message="SD ratio treatment/control", value=sd_ratio))
    return out


def t_test(
    control: ArrayLike,
    treatment: ArrayLike,
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    equal_variances: bool = False,
    practical_threshold: float | None = None,
    control_key: str = "control",
    treatment_key: str = "treatment",
) -> AnalysisResult:
    """Welch (default) or Student two-sample t-test for ȳ_T − ȳ_C.

    ``equal_variances=True`` (Student) should be chosen only when equal variances
    are justified a priori; it is not robust to unequal variances with unequal n.
    """
    validate_alpha(alpha)
    y_c, miss_c = clean_sample(control, "control")
    y_t, miss_t = clean_sample(treatment, "treatment")
    res = stats.ttest_ind(
        y_t, y_c, equal_var=equal_variances, alternative=scipy_alternative(sidedness)
    )
    ci_raw = res.confidence_interval(confidence_level=1 - alpha)
    lo = float(ci_raw.low)
    hi = float(ci_raw.high)
    ci = ConfidenceInterval(
        level=1 - alpha,
        lower=None if math.isinf(lo) else lo,
        upper=None if math.isinf(hi) else hi,
        method="welch_t" if equal_variances is False else "student_t",
    )
    diff = float(y_t.mean() - y_c.mean())
    rel, rel_ci, warnings = relative_lift_delta(y_c, y_t, alpha, sidedness)
    if miss_c or miss_t:
        warnings.append(f"Excluded missing outcomes: control={miss_c}, treatment={miss_t}.")
    diagnostics = _diagnostics(y_c, y_t)
    small = min(y_c.size, y_t.size) < SMALL_N
    skewed = any(d.severity is Severity.WARNING for d in diagnostics)
    statistic_value = float(res.statistic)
    p_value: float | None = float(res.pvalue)
    if math.isnan(statistic_value):
        p_value = None
        warnings.append("Zero variance in both arms: test undefined.")
    name = "Student's t-test" if equal_variances else "Welch's t-test"
    return AnalysisResult(
        method=MethodInfo(
            id="student_t" if equal_variances else "welch_t",
            name=name,
            reference_implementation="scipy.stats.ttest_ind",
        ),
        estimand="Difference in means ȳ_T − ȳ_C (intention-to-treat)",
        hypotheses=hypotheses("μ_T − μ_C", sidedness),
        assumptions=(
            Assumption(id="independence", description="Units are independent."),
            Assumption(
                id="approximate_normality_of_mean",
                description="Sampling distribution of each mean approximately normal (CLT).",
                status=AssumptionStatus.UNCERTAIN
                if (small or skewed)
                else AssumptionStatus.ASSUMED,
                evidence="small n or strong skewness detected" if (small or skewed) else None,
            ),
            Assumption(
                id="equal_variances",
                description="Equal population variances (Student only).",
                status=AssumptionStatus.ASSUMED,
            )
            if equal_variances
            else Assumption(
                id="no_equal_variance_assumption",
                description="Welch does not assume equal variances.",
                status=AssumptionStatus.SATISFIED,
            ),
        ),
        arms=(arm_summary(control_key, y_c), arm_summary(treatment_key, y_t)),
        statistic=Statistic(name="t", value=statistic_value, df=float(res.df)),
        p_value=p_value,
        confidence_interval=ci,
        effect_size=EffectSize(
            name="hedges_g",
            value=hedges_g(y_c, y_t),
            description="Standardized mean difference (pooled SD) with small-sample correction",
        ),
        lift=Lift(
            absolute=LiftEstimate(estimate=diff, ci=ci),
            relative=LiftEstimate(estimate=rel, ci=rel_ci),
        ),
        practical_significance=classify_practical(ci, diff, practical_threshold),
        diagnostics=tuple(diagnostics),
        warnings=tuple(warnings),
        limitations=(
            "Means are sensitive to outliers and heavy tails; consider the bootstrap and a "
            "rank-based analysis as complementary (different estimands).",
            "Valid only if the unit of randomization equals the unit of analysis.",
        ),
        extra={"cohens_d": cohens_d(y_c, y_t)},
        provenance=provenance(
            {
                "alpha": alpha,
                "sidedness": sidedness.value,
                "equal_variances": equal_variances,
                "practical_threshold": practical_threshold,
            }
        ),
    )

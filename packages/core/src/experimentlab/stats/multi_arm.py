"""Explicit omnibus tests for independent groups; spec: statistics/multi-arm.md.

Global evidence does not identify an arm or estimate a treatment-control lift.
"""

import math
from collections.abc import Mapping

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats
from statsmodels.stats.oneway import anova_oneway

from experimentlab.contracts import (
    AnalysisResult,
    ArmSummary,
    Assumption,
    AssumptionStatus,
    Diagnostic,
    Hypotheses,
    MethodInfo,
    Severity,
    Sidedness,
    Statistic,
)
from experimentlab.stats._arrays import clean_sample
from experimentlab.stats._common import provenance, validate_alpha


def _samples(
    groups: Mapping[str, ArrayLike],
) -> tuple[dict[str, NDArray[np.float64]], dict[str, int]]:
    if not isinstance(groups, Mapping) or len(groups) < 2:
        raise ValueError("groups must map at least two distinct named arms to 1-D samples")
    samples, missing = {}, {}
    for key, values in groups.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("arm keys must be nonblank strings")
        raw = np.asarray(values)
        if raw.ndim != 1 or np.iscomplexobj(raw):
            raise ValueError(f"{key}: expected a 1-D real numeric sample")
        samples[key], missing[key] = clean_sample(raw, key)
    return samples, missing


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _summaries(samples: Mapping[str, NDArray[np.float64]]) -> tuple[ArmSummary, ...]:
    with np.errstate(over="ignore", invalid="ignore"):
        return tuple(
            ArmSummary(
                key=key,
                n=len(values),
                mean=_finite(float(values.mean())),
                sd=_finite(float(values.std(ddof=1))),
                median=_finite(float(np.median(values))),
            )
            for key, values in samples.items()
        )


def _result(
    samples: Mapping[str, NDArray[np.float64]],
    missing: dict[str, int],
    *,
    method: MethodInfo,
    rank_based: bool,
    alpha: float,
    statistic: Statistic | None,
    p_value: float | None,
    df_denom: float | None = None,
    warnings: list[str],
    equal_variances: bool | None = None,
) -> AnalysisResult:
    diagnostics = [
        Diagnostic(
            id=f"missing_{key}",
            message=f"Excluded missing outcomes in arm {key} (complete-case analysis).",
            value=float(count),
            severity=Severity.WARNING if count else Severity.INFO,
        )
        for key, count in missing.items()
    ]
    if any(missing.values()):
        warnings.append("Missing outcomes excluded; complete-case selection may bias inference.")
    small = min(len(y) for y in samples.values()) < (5 if rank_based else 30)
    if small:
        warnings.append(
            "Small groups: the chi-square approximation may be unreliable (n < 5)."
            if rank_based
            else "Small groups: normal sampling distributions require substantive justification."
        )
    if not rank_based:
        for key, values in samples.items():
            with np.errstate(over="ignore", invalid="ignore"):
                # Center and scale first to avoid overflow in skewness moments.
                scale = float(np.max(np.abs(values)))
                scaled = values / scale if scale else values
                skew = float(stats.skew(scaled)) if np.ptp(scaled) > 0 else 0.0
            strong = math.isfinite(skew) and abs(skew) > 2 and len(values) < 1000
            diagnostics.append(
                Diagnostic(
                    id=f"skewness_{key}",
                    message=f"Sample skewness in arm {key}.",
                    value=_finite(skew),
                    severity=Severity.WARNING if strong else Severity.INFO,
                )
            )
            if strong:
                warnings.append(f"Strong skewness in arm {key}: mean-test approximation may fail.")
    assumptions = [
        Assumption(
            id="independent_units",
            description="One independent observation per randomization/analysis unit; no pairing.",
        ),
        Assumption(
            id="causal_identification",
            description="A causal reading requires valid random assignment and ITT population.",
        ),
        Assumption(
            id="rank_approximation" if rank_based else "normal_sampling_distributions",
            description=(
                "Group sizes support the chi-square approximation."
                if rank_based
                else "Group means have approximately normal sampling distributions."
            ),
            status=AssumptionStatus.UNCERTAIN
            if small or any(d.severity == Severity.WARNING for d in diagnostics)
            else AssumptionStatus.ASSUMED,
        ),
    ]
    if not rank_based:
        assumptions.append(
            Assumption(
                id="equal_variances" if equal_variances else "unequal_variances_allowed",
                description="Equal population variances justified in advance."
                if equal_variances
                else "Welch permits unequal positive population variances.",
            )
        )
    return AnalysisResult(
        method=method,
        estimand="Omnibus comparison of independent outcome distributions through pooled ranks"
        if rank_based
        else "Omnibus comparison of population means across independent arms",
        hypotheses=Hypotheses(
            null="All group outcome distributions are identical."
            if rank_based
            else "All group population means are equal.",
            alternative="At least one group differs in the rank-based comparison."
            if rank_based
            else "At least one group population mean differs.",
            sidedness=Sidedness.TWO_SIDED,
        ),
        assumptions=tuple(assumptions),
        arms=_summaries(samples),
        statistic=statistic,
        p_value=p_value,
        diagnostics=tuple(diagnostics),
        warnings=tuple(warnings),
        limitations=(
            "Global rejection does not identify which arms differ or justify a rollout.",
            "No pairwise effect, lift or simultaneous confidence interval is estimated.",
            "A rank test is not a test of means; median/location claims require common shape "
            "and scale, and it is not sensitive to every distribution difference."
            if rank_based
            else "Approximate mean inference can be unreliable for skewed small samples; "
            "classical ANOVA additionally requires equal population variances.",
        ),
        extra={"df_denom": df_denom} if not rank_based else {},
        provenance=provenance(
            {
                "alpha": alpha,
                "arm_order": list(samples),
                "excluded_missing": missing,
                "equal_variances": equal_variances,
            }
        ),
    )


def one_way_anova(
    groups: Mapping[str, ArrayLike], *, alpha: float = 0.05, equal_variances: bool = False
) -> AnalysisResult:
    """Welch by default; classical ANOVA only with explicitly equal variances.

    Both F degrees of freedom are retained; no directional or pairwise verdict.
    A zero sample variance makes Welch unavailable, without switching methods.
    """
    validate_alpha(alpha)
    if not isinstance(equal_variances, bool):
        raise ValueError("equal_variances must be an explicit boolean")
    samples, missing = _samples(groups)
    values = tuple(samples.values())
    warnings: list[str] = []
    statistic, p_value, df_denom = None, None, None
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        variances = np.array([np.var(y, ddof=1) for y in values])
        means = np.array([y.mean() for y in values])
        if not np.all(np.isfinite(variances)) or not np.all(np.isfinite(means)):
            warnings.append("Non-finite sample moments: ANOVA inference unavailable.")
        elif (not equal_variances and np.any(variances == 0)) or np.all(variances == 0):
            warnings.append("Zero within-group variance: requested ANOVA inference unavailable.")
        else:
            res = anova_oneway(values, use_var="equal" if equal_variances else "unequal")
            f, p, df1, df2 = map(float, (res.statistic, res.pvalue, res.df_num, res.df_denom))
            if all(math.isfinite(x) for x in (f, p, df1, df2)) and df1 > 0 and df2 > 0:
                statistic, p_value, df_denom = Statistic(name="F", value=f, df=df1), p, df2
            else:
                warnings.append("Non-finite ANOVA statistic or degrees of freedom: unavailable.")
    return _result(
        samples,
        missing,
        method=MethodInfo(
            id="one_way_anova" if equal_variances else "welch_anova",
            name="One-way ANOVA" if equal_variances else "Welch's one-way ANOVA",
            reference_implementation="statsmodels.stats.oneway.anova_oneway",
        ),
        rank_based=False,
        alpha=alpha,
        statistic=statistic,
        p_value=p_value,
        df_denom=df_denom,
        warnings=warnings,
        equal_variances=equal_variances,
    )


def kruskal_wallis(groups: Mapping[str, ArrayLike], *, alpha: float = 0.05) -> AnalysisResult:
    """Tie-corrected Kruskal–Wallis H with chi-square approximation.

    Location/median interpretations need a common-shape shift model. No mean
    effect is returned; all-identical outcomes make rank inference unavailable.
    """
    validate_alpha(alpha)
    samples, missing = _samples(groups)
    values = tuple(samples.values())
    warnings: list[str] = []
    statistic, p_value = None, None
    first = values[0][0]
    if all(np.all(y == first) for y in values):
        warnings.append("All pooled outcomes identical: rank inference unavailable.")
    else:
        res = stats.kruskal(*values)
        h, p = float(res.statistic), float(res.pvalue)
        if math.isfinite(h) and math.isfinite(p):
            statistic, p_value = Statistic(name="H", value=h, df=len(values) - 1), p
        else:
            warnings.append("Non-finite rank statistic: inference unavailable.")
    return _result(
        samples,
        missing,
        method=MethodInfo(
            id="kruskal_wallis",
            name="Kruskal–Wallis test",
            reference_implementation="scipy.stats.kruskal",
        ),
        rank_based=True,
        alpha=alpha,
        statistic=statistic,
        p_value=p_value,
        warnings=warnings,
    )

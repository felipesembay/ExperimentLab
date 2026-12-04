"""Rank-based comparison of two independent samples.

Mann–Whitney U tests H0: P(Y_T > Y_C) + ½P(Y_T = Y_C) = ½ (stochastic equality).
It is not a test of medians or means. The Hodges–Lehmann estimator is an estimate
of a location shift and is only interpretable as such under the shift model.
"""

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats

from experimentlab.contracts import (
    AnalysisResult,
    Assumption,
    AssumptionStatus,
    ConfidenceInterval,
    Diagnostic,
    EffectSize,
    Hypotheses,
    MethodInfo,
    Sidedness,
    Statistic,
)
from experimentlab.stats._arrays import clean_sample
from experimentlab.stats._common import provenance, scipy_alternative, validate_alpha
from experimentlab.stats.means import arm_summary

MAX_PAIRS_HL = 25_000_000  # memory guard for the O(n_C·n_T) Hodges–Lehmann computation


def hodges_lehmann(
    y_c: NDArray[np.float64], y_t: NDArray[np.float64], alpha: float
) -> tuple[float, float, float] | None:
    """Median of pairwise differences (T − C) with the distribution-free CI.

    CI uses the order statistics D_(k) and D_(N−k+1), k from the normal approximation
    to the null distribution of U (no tie correction). Returns None if too large.
    """
    n_c, n_t = y_c.size, y_t.size
    n_pairs = n_c * n_t
    if n_pairs > MAX_PAIRS_HL:
        return None
    diffs = np.sort(np.subtract.outer(y_t, y_c).ravel())
    est = float(np.median(diffs))
    z = float(stats.norm.ppf(1 - alpha / 2))
    k = math.floor(n_pairs / 2 - z * math.sqrt(n_c * n_t * (n_c + n_t + 1) / 12))
    k = max(k, 1)
    return est, float(diffs[k - 1]), float(diffs[n_pairs - k])


def mann_whitney_test(
    control: ArrayLike,
    treatment: ArrayLike,
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    control_key: str = "control",
    treatment_key: str = "treatment",
) -> AnalysisResult:
    validate_alpha(alpha)
    y_c, miss_c = clean_sample(control, "control", min_n=1)
    y_t, miss_t = clean_sample(treatment, "treatment", min_n=1)
    res = stats.mannwhitneyu(y_t, y_c, alternative=scipy_alternative(sidedness), method="auto")
    u_t = float(res.statistic)
    n_pairs = y_c.size * y_t.size
    cles = u_t / n_pairs  # P(Y_T > Y_C) + 0.5 P(Y_T = Y_C)
    rank_biserial = 2.0 * cles - 1.0
    warnings: list[str] = []
    if miss_c or miss_t:
        warnings.append(f"Excluded missing outcomes: control={miss_c}, treatment={miss_t}.")
    ties = 1.0 - np.unique(np.concatenate([y_c, y_t])).size / (y_c.size + y_t.size)
    diagnostics = [Diagnostic(id="tie_fraction", message="Share of tied values", value=float(ties))]
    hl = hodges_lehmann(y_c, y_t, alpha)
    extra: dict[str, object] = {"common_language_effect_size": cles}
    ci = None
    if hl is None:
        warnings.append(
            "Hodges–Lehmann shift not computed (sample too large for pairwise differences)."
        )
    else:
        extra["hodges_lehmann_shift"] = hl[0]
        ci = ConfidenceInterval(
            level=1 - alpha, lower=hl[1], upper=hl[2], method="hodges_lehmann_distribution_free"
        )
        if ties > 0.1:
            warnings.append(
                "Many ties: the Hodges–Lehmann interval (no tie correction) is approximate."
            )
    return AnalysisResult(
        method=MethodInfo(
            id="mann_whitney_u",
            name="Mann–Whitney U test",
            reference_implementation="scipy.stats.mannwhitneyu",
        ),
        estimand=(
            "P(Y_T > Y_C) + ½·P(Y_T = Y_C) (stochastic superiority); not a difference in means"
        ),
        hypotheses=_hyp(sidedness),
        assumptions=(
            Assumption(id="independence", description="Units are independent."),
            Assumption(
                id="shift_model_for_hl",
                description="Hodges–Lehmann CI interpretable as a location shift only if "
                "distributions differ by a shift.",
                status=AssumptionStatus.ASSUMED,
            ),
        ),
        arms=(arm_summary(control_key, y_c), arm_summary(treatment_key, y_t))
        if min(y_c.size, y_t.size) >= 2
        else (),
        statistic=Statistic(name="U_treatment", value=u_t),
        p_value=float(res.pvalue),
        confidence_interval=ci,
        effect_size=EffectSize(
            name="rank_biserial",
            value=rank_biserial,
            description="2·P(Y_T > Y_C) − 1 (ties counted half)",
        ),
        diagnostics=tuple(diagnostics),
        warnings=tuple(warnings),
        limitations=(
            "Not a test of medians or means; a significant result can arise from differences "
            "in shape or spread.",
            "Not comparable with the mean-based lift; report both only as different estimands.",
        ),
        extra=extra,
        provenance=provenance({"alpha": alpha, "sidedness": sidedness.value}),
    )


def _hyp(sidedness: Sidedness) -> Hypotheses:
    alt = {
        Sidedness.TWO_SIDED: "P(Y_T > Y_C) + ½P(=) ≠ ½",
        Sidedness.GREATER: "P(Y_T > Y_C) + ½P(=) > ½",
        Sidedness.LESS: "P(Y_T > Y_C) + ½P(=) < ½",
    }[sidedness]
    return Hypotheses(null="P(Y_T > Y_C) + ½P(=) = ½", alternative=alt, sidedness=sidedness)

"""Logistic regression for a binary outcome on treatment (optionally with covariates).

The treatment coefficient is a log odds ratio. With covariates it is a *conditional*
odds ratio, which differs from the marginal OR even under randomization
(non-collapsibility); the marginal risk difference from the raw proportions is
reported in ``lift``.
"""

import math
import warnings as _warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from numpy.typing import ArrayLike
from scipy import stats

from experimentlab.contracts import (
    AnalysisResult,
    ArmSummary,
    Assumption,
    ConfidenceInterval,
    EffectSize,
    Lift,
    LiftEstimate,
    MethodInfo,
    Sidedness,
    Statistic,
)
from experimentlab.stats._common import hypotheses, normal_p_value, provenance, validate_alpha


def logistic_regression(
    outcome: ArrayLike,
    treated: ArrayLike,
    covariates: pd.DataFrame | None = None,
    *,
    alpha: float = 0.05,
    sidedness: Sidedness = Sidedness.TWO_SIDED,
    robust: bool = True,
    control_key: str = "control",
    treatment_key: str = "treatment",
) -> AnalysisResult:
    """Fit logit(P(Y=1)) = b0 + b1·T (+ covariates) and test b1.

    ``treated`` is a 0/1 indicator. Covariates must be pre-treatment (caller's
    responsibility, enforced by the plan in Phase 3). ``robust`` uses HC1 SEs.
    """
    validate_alpha(alpha)
    y = np.asarray(outcome, dtype=float)
    t = np.asarray(treated, dtype=float)
    if y.shape != t.shape:
        raise ValueError("outcome and treated must have the same length")
    if not np.all(np.isin(t, (0.0, 1.0))):
        raise ValueError("treated must be a 0/1 indicator")
    if not np.all(np.isin(y, (0.0, 1.0))):
        raise ValueError("outcome must be 0/1 without missing values")
    exog = pd.DataFrame({"const": 1.0, "treatment": t})
    if covariates is not None:
        if len(covariates) != len(y):
            raise ValueError("covariates must have one row per unit")
        cov = pd.get_dummies(covariates.reset_index(drop=True), drop_first=True, dtype=float)
        exog = pd.concat([exog, cov], axis=1)
    fit_warnings: list[str] = []
    with _warnings.catch_warnings(record=True) as caught:
        _warnings.simplefilter("always")
        model = sm.Logit(y, exog)
        res = model.fit(disp=0, cov_type="HC1" if robust else "nonrobust", maxiter=200)
    for w in caught:
        fit_warnings.append(f"statsmodels: {w.message}")
    if not res.mle_retvals.get("converged", True):
        fit_warnings.append("Logistic regression did not converge; results unreliable.")
    beta = float(res.params["treatment"])
    se = float(res.bse["treatment"])
    z = beta / se
    p_value = normal_p_value(z, sidedness)
    if sidedness is Sidedness.TWO_SIDED:
        zc = float(stats.norm.ppf(1 - alpha / 2))
        lo, hi = math.exp(beta - zc * se), math.exp(beta + zc * se)
    else:
        zc = float(stats.norm.ppf(1 - alpha))
        lo = math.exp(beta - zc * se) if sidedness is Sidedness.GREATER else 0.0
        hi = math.exp(beta + zc * se) if sidedness is Sidedness.LESS else math.inf
    or_ci = ConfidenceInterval(
        level=1 - alpha,
        lower=lo if lo > 0 else None,
        upper=None if math.isinf(hi) else hi,
        method="wald_log_odds" + ("_hc1" if robust else ""),
    )
    p_c = float(y[t == 0].mean())
    p_t = float(y[t == 1].mean())
    n_c = int((t == 0).sum())
    n_t = int((t == 1).sum())
    adjusted = covariates is not None
    return AnalysisResult(
        method=MethodInfo(
            id="logistic_regression",
            name="Logistic regression" + (" (covariate-adjusted)" if adjusted else ""),
            reference_implementation="statsmodels.api.Logit",
        ),
        estimand=(
            "Conditional odds ratio of treatment given covariates"
            if adjusted
            else "Odds ratio of success, treatment vs control"
        ),
        hypotheses=hypotheses("log OR", sidedness),
        assumptions=(
            Assumption(id="independence", description="Units are independent."),
            Assumption(id="logit_link", description="Log-odds linear in included covariates."),
            Assumption(
                id="pre_treatment_covariates",
                description="Covariates are measured before treatment and unaffected by it.",
            ),
        ),
        arms=(
            ArmSummary(key=control_key, n=n_c, mean=p_c, successes=int(y[t == 0].sum())),
            ArmSummary(key=treatment_key, n=n_t, mean=p_t, successes=int(y[t == 1].sum())),
        ),
        statistic=Statistic(name="z", value=z),
        p_value=p_value,
        confidence_interval=or_ci,
        effect_size=EffectSize(name="odds_ratio", value=math.exp(beta), ci=or_ci),
        lift=Lift(
            absolute=LiftEstimate(estimate=p_t - p_c),
            relative=LiftEstimate(estimate=(p_t / p_c - 1.0) if p_c > 0 else None),
        ),
        warnings=tuple(fit_warnings),
        limitations=(
            "Odds ratios are not risk ratios; with covariates the OR is conditional "
            "(non-collapsible) and not directly comparable with the unadjusted OR.",
        ),
        extra={
            "coefficients": {k: float(v) for k, v in res.params.items()},
            "standard_errors": {k: float(v) for k, v in res.bse.items()},
            "converged": bool(res.mle_retvals.get("converged", True)),
            "covariance": "HC1" if robust else "nonrobust",
        },
        provenance=provenance(
            {
                "alpha": alpha,
                "sidedness": sidedness.value,
                "robust": robust,
                "covariates": [] if covariates is None else list(covariates.columns),
            }
        ),
    )

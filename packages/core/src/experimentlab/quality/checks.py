"""Individual data-quality checks. Each returns a CheckResult (DQ-01 … DQ-12)."""

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy import stats

from experimentlab.contracts import CheckResult, CheckStatus, MetricType, Severity
from experimentlab.quality.config import QualityConfig

_SPEC = "docs/statistics/data-quality.md"


def _pass(cid: str, name: str, message: str, **evidence: object) -> CheckResult:
    return CheckResult(
        id=cid,
        name=name,
        status=CheckStatus.PASS,
        severity=Severity.INFO,
        message=message,
        evidence=evidence,
        reference=_SPEC,
    )


def _fail(cid: str, name: str, severity: Severity, message: str, **evidence: object) -> CheckResult:
    return CheckResult(
        id=cid,
        name=name,
        status=CheckStatus.FAIL,
        severity=severity,
        message=message,
        evidence=evidence,
        reference=_SPEC,
    )


def _skip(cid: str, name: str, message: str, required: bool = False) -> CheckResult:
    return CheckResult(
        id=cid,
        name=name,
        status=CheckStatus.SKIPPED,
        severity=Severity.INFO,
        message=message,
        required=required,
        reference=_SPEC,
    )


def _missing_columns(df: pd.DataFrame, cols: list[str]) -> list[str]:
    return [c for c in cols if c not in df.columns]


def check_missing(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Missing values"
    th = cfg.thresholds
    key_cols = [cfg.treatment] + ([cfg.user_id] if cfg.user_id else [])
    key_missing = {c: int(df[c].isna().sum()) for c in key_cols}
    outcome_share = {o.column: float(df[o.column].isna().mean()) for o in cfg.outcomes}
    evidence: dict[str, object] = {
        "key_columns_missing": key_missing,
        "outcome_missing_share": outcome_share,
    }
    if any(v > 0 for v in key_missing.values()):
        return _fail(
            "DQ-01",
            name,
            Severity.CRITICAL,
            "Treatment or unit identifier has missing values.",
            **evidence,
        )
    worst = max(outcome_share.values(), default=0.0)
    if worst > th.outcome_missing_critical:
        return _fail(
            "DQ-01",
            name,
            Severity.CRITICAL,
            f"Outcome missing share {worst:.1%} exceeds {th.outcome_missing_critical:.0%}; "
            "attrition may bias the comparison.",
            **evidence,
        )
    if worst > th.outcome_missing_warning:
        return _fail(
            "DQ-01",
            name,
            Severity.WARNING,
            f"Outcome missing share {worst:.1%} exceeds {th.outcome_missing_warning:.0%}.",
            **evidence,
        )
    return _pass(
        "DQ-01", name, "No missing keys; outcome missingness within tolerance.", **evidence
    )


def check_duplicate_rows(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Exact duplicate rows"
    n = int(df.duplicated().sum())
    if n > 0:
        return _fail(
            "DQ-02", name, Severity.WARNING, f"{n} exact duplicate rows found.", duplicates=n
        )
    return _pass("DQ-02", name, "No exact duplicate rows.", duplicates=0)


def check_duplicate_units(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Duplicate units within arm"
    if cfg.user_id is None:
        return _skip("DQ-03", name, "No unit identifier mapped.")
    if not cfg.one_row_per_unit:
        return _skip("DQ-03", name, "Data declared as multiple rows per unit (e.g. events).")
    sub = df[[cfg.user_id, cfg.treatment]].dropna()
    dups = int(sub.duplicated().sum())
    units = int(sub[cfg.user_id].nunique())
    share = dups / units if units else 0.0
    if share > cfg.thresholds.duplicate_units_warning:
        return _fail(
            "DQ-03",
            name,
            Severity.WARNING,
            f"{dups} repeated rows for the same unit and arm ({share:.2%} of units).",
            duplicate_rows=dups,
            share=share,
        )
    return _pass(
        "DQ-03",
        name,
        "Units appear at most once per arm (within tolerance).",
        duplicate_rows=dups,
        share=share,
    )


def check_multi_assignment(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Units assigned to more than one arm"
    if cfg.user_id is None:
        return _skip(
            "DQ-04", name, "No unit identifier mapped; cross-arm contamination cannot be checked."
        )
    sub = df[[cfg.user_id, cfg.treatment]].dropna()
    arms_per_unit = sub.groupby(cfg.user_id)[cfg.treatment].nunique()
    n_multi = int((arms_per_unit > 1).sum())
    share = n_multi / len(arms_per_unit) if len(arms_per_unit) else 0.0
    ev = {"units_in_multiple_arms": n_multi, "share": share}
    if share > cfg.thresholds.multi_assignment_critical:
        return _fail(
            "DQ-04",
            name,
            Severity.CRITICAL,
            f"{n_multi} units ({share:.2%}) appear in more than one arm.",
            **ev,
        )
    if n_multi > 0:
        return _fail(
            "DQ-04",
            name,
            Severity.WARNING,
            f"{n_multi} units ({share:.2%}) appear in more than one arm.",
            **ev,
        )
    return _pass("DQ-04", name, "No unit appears in more than one arm.", **ev)


def check_invalid_treatment(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Invalid treatment values"
    values = df[cfg.treatment].dropna().astype(str)
    bad = sorted(set(values.unique()) - set(cfg.arms))
    present = sorted(set(values.unique()) & set(cfg.arms))
    ev = {"unexpected_values": bad[:20], "arms_present": present}
    if bad:
        return _fail(
            "DQ-05",
            name,
            Severity.CRITICAL,
            f"Treatment column contains values not declared as arms: {bad[:5]}.",
            **ev,
        )
    if len(present) < len(cfg.arms):
        missing = sorted(set(cfg.arms) - set(present))
        return _fail(
            "DQ-05", name, Severity.CRITICAL, f"Declared arms absent from data: {missing}.", **ev
        )
    return _pass("DQ-05", name, "All treatment values match declared arms.", **ev)


def check_consistency(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Assignment/exposure consistency"
    if cfg.consistency_column is None or cfg.consistency_map is None:
        return _skip("DQ-06", name, "No consistency column configured.")
    expected = df[cfg.treatment].astype(str).map(cfg.consistency_map)
    mismatch = expected.notna() & (df[cfg.consistency_column] != expected)
    n_bad = int(mismatch.sum())
    share = n_bad / len(df) if len(df) else 0.0
    ev = {"mismatched_rows": n_bad, "share": share}
    if share > cfg.thresholds.inconsistency_critical:
        return _fail(
            "DQ-06",
            name,
            Severity.CRITICAL,
            f"{n_bad} rows ({share:.2%}) where the exposure does not match the assigned arm.",
            **ev,
        )
    if n_bad > 0:
        return _fail(
            "DQ-06",
            name,
            Severity.WARNING,
            f"{n_bad} rows ({share:.2%}) where the exposure does not match the assigned arm.",
            **ev,
        )
    return _pass("DQ-06", name, "Exposure matches assignment for all rows.", **ev)


def check_impossible_values(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Impossible values"
    if not cfg.outcomes:
        return _skip("DQ-07", name, "No outcomes mapped.")
    problems: dict[str, int] = {}
    for o in cfg.outcomes:
        col = pd.to_numeric(df[o.column], errors="coerce")
        non_numeric = int(col.isna().sum() - df[o.column].isna().sum())
        bad = non_numeric
        if o.type is MetricType.BINARY:
            bad += int((~col.dropna().isin([0, 1])).sum())
        if o.non_negative or o.type is MetricType.COUNT:
            bad += int((col.dropna() < 0).sum())
        if o.type is MetricType.COUNT:
            vals = col.dropna()
            bad += int((vals != np.floor(vals)).sum())
        if bad:
            problems[o.column] = bad
    if problems:
        return _fail(
            "DQ-07",
            name,
            Severity.CRITICAL,
            f"Outcomes with impossible values: {problems}.",
            invalid_counts=problems,
        )
    return _pass("DQ-07", name, "Outcome values are within their valid domains.")


def check_outliers(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Outliers (robust z-score)"
    cont = [o for o in cfg.outcomes if o.type in (MetricType.CONTINUOUS, MetricType.COUNT)]
    if not cont:
        return _skip("DQ-08", name, "No continuous or count outcomes mapped.")
    shares: dict[str, float] = {}
    max_z: dict[str, float] = {}
    for o in cont:
        x = pd.to_numeric(df[o.column], errors="coerce").dropna().to_numpy(dtype=float)
        if x.size == 0:
            continue
        if np.all(x >= 0):
            x = np.log1p(x)
        med = np.median(x)
        mad = 1.4826 * np.median(np.abs(x - med))
        if mad == 0:
            shares[o.column] = float(np.mean(x != med))
            continue
        z = np.abs(x - med) / mad
        shares[o.column] = float(np.mean(z > cfg.thresholds.outlier_robust_z))
        max_z[o.column] = float(z.max())
    tol = cfg.thresholds.outlier_tolerance
    worst = max(shares.values(), default=0.0)
    if tol is not None and worst > tol:
        return _fail(
            "DQ-08",
            name,
            Severity.WARNING,
            f"Outlier share {worst:.2%} exceeds declared tolerance {tol:.2%}.",
            outlier_share=shares,
            max_robust_z=max_z,
        )
    return _pass(
        "DQ-08",
        name,
        "Outlier shares reported for information; decide treatment (e.g. winsorization) "
        "in the plan, not after seeing results.",
        outlier_share=shares,
        max_robust_z=max_z,
    )


def unit_counts(df: pd.DataFrame, cfg: QualityConfig) -> dict[str, int]:
    """Units per arm (distinct unit ids if mapped, else rows)."""
    sub = df[df[cfg.treatment].astype(str).isin(cfg.arms)]
    if cfg.user_id is not None:
        counts = sub.groupby(sub[cfg.treatment].astype(str))[cfg.user_id].nunique()
    else:
        counts = sub[cfg.treatment].astype(str).value_counts()
    return {a: int(counts.get(a, 0)) for a in cfg.arms}


def srm_test(
    observed: dict[str, int], expected_allocation: dict[str, float]
) -> tuple[float, float]:
    """χ² goodness-of-fit of observed arm counts vs declared allocation. Returns (χ², p)."""
    arms = list(expected_allocation)
    obs = np.array([observed[a] for a in arms], dtype=float)
    exp = np.array([expected_allocation[a] for a in arms]) * obs.sum()
    res = stats.chisquare(obs, exp)
    return float(res.statistic), float(res.pvalue)


def check_srm(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Sample ratio mismatch (SRM)"
    if cfg.expected_allocation is None:
        return _skip(
            "DQ-09",
            name,
            "Expected allocation not declared: SRM cannot be assessed (insufficient information).",
            required=True,
        )
    observed = unit_counts(df, cfg)
    total = sum(observed.values())
    if total == 0:
        return _skip("DQ-09", name, "No units in declared arms.", required=True)
    chi2, p = srm_test(observed, cfg.expected_allocation)
    ev = {
        "observed": observed,
        "observed_share": {a: observed[a] / total for a in cfg.arms},
        "expected_share": dict(cfg.expected_allocation),
        "chi2": chi2,
        "p_value": p,
        "threshold": cfg.thresholds.srm_p_value,
    }
    if p < cfg.thresholds.srm_p_value:
        return _fail(
            "DQ-09",
            name,
            Severity.CRITICAL,
            f"Sample ratio mismatch detected (χ² p = {p:.2g}). Assignment or logging may be "
            "broken; results are not trustworthy until the cause is found.",
            **ev,
        )
    return _pass(
        "DQ-09",
        name,
        "No sample ratio mismatch detected at the configured threshold. This does not prove "
        "that randomization was implemented correctly.",
        **ev,
    )


def standardized_mean_difference(x_t: NDArray[np.float64], x_c: NDArray[np.float64]) -> float:
    """SMD = (x̄_T − x̄_C) / √((s_T² + s_C²) / 2). Binary covariates use p(1−p) variances."""
    vt, vc = float(np.var(x_t, ddof=1)), float(np.var(x_c, ddof=1))
    denom = np.sqrt((vt + vc) / 2.0)
    if denom == 0:
        return 0.0 if float(np.mean(x_t)) == float(np.mean(x_c)) else float("inf")
    return float((np.mean(x_t) - np.mean(x_c)) / denom)


def check_balance(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Covariate balance (SMD)"
    if not cfg.covariates:
        return _skip(
            "DQ-10", name, "No pre-treatment covariates mapped; balance cannot be assessed."
        )
    design = pd.get_dummies(df[list(cfg.covariates)], drop_first=False, dtype=float)
    arm = df[cfg.treatment].astype(str)
    smd: dict[str, dict[str, float]] = {}
    worst = 0.0
    for t in cfg.arms:
        if t == cfg.control:
            continue
        row: dict[str, float] = {}
        for col in design.columns:
            xc = design.loc[arm == cfg.control, col].dropna().to_numpy()
            xt = design.loc[arm == t, col].dropna().to_numpy()
            if xc.size < 2 or xt.size < 2:
                continue
            v = standardized_mean_difference(xt, xc)
            row[str(col)] = v
            worst = max(worst, abs(v))
        smd[t] = row
    ev = {"smd": smd, "max_abs_smd": worst}
    th = cfg.thresholds
    if worst > th.smd_critical:
        return _fail(
            "DQ-10",
            name,
            Severity.CRITICAL,
            f"Severe covariate imbalance (max |SMD| = {worst:.3f} > {th.smd_critical}).",
            **ev,
        )
    if worst > th.smd_warning:
        return _fail(
            "DQ-10",
            name,
            Severity.WARNING,
            f"Covariate imbalance (max |SMD| = {worst:.3f} > {th.smd_warning}).",
            **ev,
        )
    return _pass(
        "DQ-10",
        name,
        f"No detectable covariate imbalance (max |SMD| = {worst:.3f}). Balance on observed "
        "covariates does not establish balance on unobserved ones.",
        **ev,
    )


def check_temporal(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Temporal consistency"
    if cfg.timestamp is None:
        return _skip("DQ-11", name, "No timestamp mapped.")
    ts = pd.to_datetime(df[cfg.timestamp], errors="coerce", utc=True)
    unparseable = int(ts.isna().sum() - df[cfg.timestamp].isna().sum())
    ev: dict[str, object] = {"unparseable": unparseable, "min": str(ts.min()), "max": str(ts.max())}
    outside_share = 0.0
    if cfg.window is not None:
        start = pd.Timestamp(cfg.window[0])
        end = pd.Timestamp(cfg.window[1])
        start = start.tz_localize("UTC") if start.tzinfo is None else start.tz_convert("UTC")
        end = end.tz_localize("UTC") if end.tzinfo is None else end.tz_convert("UTC")
        outside = ((ts < start) | (ts > end)) & ts.notna()
        outside_share = float(outside.mean())
        ev["outside_window_share"] = outside_share
    if unparseable or outside_share > cfg.thresholds.temporal_warning:
        return _fail(
            "DQ-11",
            name,
            Severity.WARNING,
            f"{unparseable} unparseable timestamps; "
            f"{outside_share:.2%} outside the planned window.",
            **ev,
        )
    return _pass("DQ-11", name, "Timestamps parse and fall within the planned window.", **ev)


def check_unit_mismatch(df: pd.DataFrame, cfg: QualityConfig) -> CheckResult:
    name = "Randomization vs analysis unit"
    if cfg.randomization_unit is None or cfg.analysis_unit is None:
        return _skip("DQ-12", name, "Randomization and analysis units not declared.")
    if cfg.randomization_unit == cfg.analysis_unit:
        return _pass("DQ-12", name, "Analysis unit equals randomization unit.")
    if cfg.cluster_id is None:
        return _fail(
            "DQ-12",
            name,
            Severity.CRITICAL,
            f"Randomized by {cfg.randomization_unit!r} but analysed by {cfg.analysis_unit!r} "
            "without a cluster identifier: unit-level tests will understate uncertainty.",
        )
    return _pass(
        "DQ-12",
        name,
        f"Analysis unit differs from randomization unit; use cluster-robust methods "
        f"clustered on {cfg.cluster_id!r}.",
        cluster_id=cfg.cluster_id,
    )


ALL_CHECKS = (
    check_missing,
    check_duplicate_rows,
    check_duplicate_units,
    check_multi_assignment,
    check_invalid_treatment,
    check_consistency,
    check_impossible_values,
    check_outliers,
    check_srm,
    check_balance,
    check_temporal,
    check_unit_mismatch,
)


def validate_columns(df: pd.DataFrame, cfg: QualityConfig) -> None:
    cols = [cfg.treatment, *(o.column for o in cfg.outcomes), *cfg.covariates]
    for opt in (cfg.user_id, cfg.timestamp, cfg.consistency_column, cfg.cluster_id):
        if opt is not None:
            cols.append(opt)
    missing = _missing_columns(df, cols)
    if missing:
        raise KeyError(f"columns not found in data: {missing}")

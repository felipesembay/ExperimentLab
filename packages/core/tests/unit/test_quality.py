"""Data-quality checks DQ-01 … DQ-12 and overall status rule (docs/statistics/data-quality.md)."""

from datetime import datetime

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy import stats

from experimentlab.contracts import CheckResult, CheckStatus, MetricType, QualityStatus, Severity
from experimentlab.quality import (
    OutcomeSpec,
    QualityConfig,
    Thresholds,
    overall_status,
    run_quality_checks,
    srm_test,
    standardized_mean_difference,
)


def _clean(n: int = 2000, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    arm = np.where(np.arange(n) % 2 == 0, "control", "treatment")
    return pd.DataFrame(
        {
            "user": np.arange(n),
            "arm": arm,
            "converted": (rng.random(n) < 0.1).astype(int),
            "revenue": rng.gamma(2.0, 10.0, n),
            "age": rng.normal(40, 10, n),
            "segment": rng.choice(["a", "b"], n),
            "ts": pd.date_range("2026-01-01", periods=n, freq="min"),
        }
    )


def _cfg(**kw: object) -> QualityConfig:
    base: dict[str, object] = {
        "treatment": "arm",
        "arms": ("control", "treatment"),
        "control": "control",
        "user_id": "user",
        "outcomes": (
            OutcomeSpec("converted", MetricType.BINARY),
            OutcomeSpec("revenue", MetricType.CONTINUOUS, non_negative=True),
        ),
        "expected_allocation": {"control": 0.5, "treatment": 0.5},
        "covariates": ("age", "segment"),
        "timestamp": "ts",
        "window": (datetime(2026, 1, 1), datetime(2026, 1, 3)),
        "randomization_unit": "user",
        "analysis_unit": "user",
    }
    base.update(kw)
    return QualityConfig(**base)  # type: ignore[arg-type]


def _check(report_checks: tuple[CheckResult, ...], cid: str) -> CheckResult:
    return next(c for c in report_checks if c.id == cid)


def test_clean_data_is_valid_with_careful_wording() -> None:
    r = run_quality_checks(_clean(), _cfg())
    assert r.overall_status is QualityStatus.VALID, [
        c for c in r.checks if c.status is CheckStatus.FAIL
    ]
    assert not r.blocks_confirmatory
    assert "do not prove" in r.summary
    srm = _check(r.checks, "DQ-09")
    assert "does not prove" in srm.message


def test_srm_requires_declared_allocation() -> None:
    r = run_quality_checks(_clean(), _cfg(expected_allocation=None))
    assert _check(r.checks, "DQ-09").status is CheckStatus.SKIPPED
    assert r.overall_status is QualityStatus.INSUFFICIENT_INFORMATION
    assert not r.blocks_confirmatory


def test_srm_detected_is_critical() -> None:
    df = _clean(10_000)
    df = df.drop(df[(df.arm == "treatment")].index[:600])  # lose 12 % of treatment
    r = run_quality_checks(df, _cfg())
    srm = _check(r.checks, "DQ-09")
    assert srm.status is CheckStatus.FAIL
    assert srm.severity is Severity.CRITICAL
    assert r.overall_status is QualityStatus.INVALID
    assert r.blocks_confirmatory


def test_srm_matches_scipy_chisquare_multiarm() -> None:
    obs = {"a": 1010, "b": 980, "c": 2050}
    chi2, p = srm_test(obs, {"a": 0.25, "b": 0.25, "c": 0.5})
    ref = stats.chisquare([1010, 980, 2050], np.array([0.25, 0.25, 0.5]) * 4040)
    assert chi2 == pytest.approx(ref.statistic, rel=1e-12)
    assert p == pytest.approx(ref.pvalue, rel=1e-12)


def test_missing_values() -> None:
    df = _clean()
    df.loc[:300, "revenue"] = np.nan  # ~15 %
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-01").severity is Severity.WARNING
    df.loc[:600, "revenue"] = np.nan  # ~30 %
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-01").severity is Severity.CRITICAL
    df2 = _clean()
    df2.loc[3, "arm"] = None
    assert _check(run_quality_checks(df2, _cfg()).checks, "DQ-01").severity is Severity.CRITICAL


def test_duplicates_and_multi_assignment() -> None:
    df = _clean()
    dup = pd.concat([df, df.iloc[:10]], ignore_index=True)
    r = run_quality_checks(dup, _cfg())
    assert _check(r.checks, "DQ-02").status is CheckStatus.FAIL
    assert _check(r.checks, "DQ-03").status is CheckStatus.FAIL
    cross = df.copy()
    extra = cross.iloc[:5].copy()
    extra["arm"] = np.where(extra["arm"] == "control", "treatment", "control")
    cross = pd.concat([cross, extra], ignore_index=True)
    c = _check(run_quality_checks(cross, _cfg()).checks, "DQ-04")
    assert c.severity is Severity.WARNING
    many = pd.concat(
        [
            df,
            df.iloc[:100].assign(
                arm=lambda d: np.where(d.arm == "control", "treatment", "control")
            ),
        ]
    )
    assert _check(run_quality_checks(many, _cfg()).checks, "DQ-04").severity is Severity.CRITICAL


def test_invalid_and_absent_arms() -> None:
    df = _clean()
    df.loc[0, "arm"] = "treatmnet"
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-05").severity is Severity.CRITICAL
    only = _clean()
    only["arm"] = "control"
    r = run_quality_checks(only, _cfg())
    assert _check(r.checks, "DQ-05").severity is Severity.CRITICAL


def test_consistency_column() -> None:
    df = _clean()
    df["page"] = np.where(df.arm == "control", "old", "new")
    cfg = _cfg(consistency_column="page", consistency_map={"control": "old", "treatment": "new"})
    assert _check(run_quality_checks(df, cfg).checks, "DQ-06").status is CheckStatus.PASS
    df.loc[:4, "page"] = "zzz"
    assert _check(run_quality_checks(df, cfg).checks, "DQ-06").severity is Severity.WARNING
    df.loc[:100, "page"] = "zzz"
    assert _check(run_quality_checks(df, cfg).checks, "DQ-06").severity is Severity.CRITICAL
    with pytest.raises(ValueError, match="together"):
        _cfg(consistency_column="page")


def test_impossible_values() -> None:
    df = _clean()
    df.loc[0, "converted"] = 2
    df.loc[1, "revenue"] = -5.0
    c = _check(run_quality_checks(df, _cfg()).checks, "DQ-07")
    assert c.severity is Severity.CRITICAL
    assert c.evidence["invalid_counts"] == {"converted": 1, "revenue": 1}
    counts = _clean().assign(sessions=1.5)
    cfg = _cfg(outcomes=(OutcomeSpec("sessions", MetricType.COUNT),))
    assert _check(run_quality_checks(counts, cfg).checks, "DQ-07").status is CheckStatus.FAIL


def test_outliers_informational_unless_tolerance() -> None:
    df = _clean()
    df.loc[:40, "revenue"] = 1e7
    r = run_quality_checks(df, _cfg())
    assert _check(r.checks, "DQ-08").status is CheckStatus.PASS
    assert _check(r.checks, "DQ-08").evidence["outlier_share"]["revenue"] > 0.01  # type: ignore[index]
    strict = _cfg(thresholds=Thresholds(outlier_tolerance=0.005))
    assert _check(run_quality_checks(df, strict).checks, "DQ-08").severity is Severity.WARNING


def test_balance_smd() -> None:
    df = _clean()
    df.loc[df.arm == "treatment", "age"] += 2.0  # SMD ≈ 0.2
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-10").severity is Severity.WARNING
    df.loc[df.arm == "treatment", "age"] += 3.0  # SMD ≈ 0.5
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-10").severity is Severity.CRITICAL
    r = run_quality_checks(_clean(), _cfg(covariates=()))
    assert _check(r.checks, "DQ-10").status is CheckStatus.SKIPPED
    assert r.overall_status is QualityStatus.VALID  # balance is not required


def test_smd_formula() -> None:
    xt = np.array([1.0, 2.0, 3.0, 4.0])
    xc = np.array([0.0, 1.0, 2.0, 3.0])
    assert standardized_mean_difference(xt, xc) == pytest.approx(1.0 / np.std(xt, ddof=1))
    assert standardized_mean_difference(np.ones(3), np.ones(3)) == 0.0
    assert standardized_mean_difference(np.ones(3), np.zeros(3)) == float("inf")


def test_temporal() -> None:
    df = _clean()
    df.loc[:100, "ts"] = pd.Timestamp("2025-06-01")
    assert _check(run_quality_checks(df, _cfg()).checks, "DQ-11").severity is Severity.WARNING
    r = run_quality_checks(_clean(), _cfg(timestamp=None))
    assert _check(r.checks, "DQ-11").status is CheckStatus.SKIPPED


def test_unit_mismatch() -> None:
    df = _clean().assign(store=lambda d: d.user // 100)
    bad = _cfg(randomization_unit="store", analysis_unit="user")
    assert _check(run_quality_checks(df, bad).checks, "DQ-12").severity is Severity.CRITICAL
    ok = _cfg(randomization_unit="store", analysis_unit="user", cluster_id="store")
    assert _check(run_quality_checks(df, ok).checks, "DQ-12").status is CheckStatus.PASS


def test_skips_without_user_id_and_events_mode() -> None:
    r = run_quality_checks(_clean(), _cfg(user_id=None))
    assert _check(r.checks, "DQ-03").status is CheckStatus.SKIPPED
    assert _check(r.checks, "DQ-04").status is CheckStatus.SKIPPED
    ev = run_quality_checks(_clean(), _cfg(one_row_per_unit=False))
    assert _check(ev.checks, "DQ-03").status is CheckStatus.SKIPPED
    none = run_quality_checks(_clean(), _cfg(outcomes=(), randomization_unit=None))
    assert _check(none.checks, "DQ-07").status is CheckStatus.SKIPPED
    assert _check(none.checks, "DQ-08").status is CheckStatus.SKIPPED
    assert _check(none.checks, "DQ-12").status is CheckStatus.SKIPPED


def test_config_validation_and_missing_columns() -> None:
    with pytest.raises(ValueError, match="control"):
        _cfg(control="x")
    with pytest.raises(ValueError, match="unique"):
        _cfg(arms=("control", "control"))
    with pytest.raises(ValueError, match="keys"):
        _cfg(expected_allocation={"control": 1.0})
    with pytest.raises(ValueError, match="sum to 1"):
        _cfg(expected_allocation={"control": 0.6, "treatment": 0.6})
    with pytest.raises(KeyError, match="columns not found"):
        run_quality_checks(_clean().drop(columns="age"), _cfg())


def _cr(status: CheckStatus, severity: Severity, required: bool = False) -> CheckResult:
    return CheckResult(
        id="x", name="x", status=status, severity=severity, message="", required=required
    )


@given(
    st.lists(st.sampled_from(["pass", "warn", "crit", "skip", "skip_req"]), min_size=1, max_size=12)
)
def test_overall_status_rule(kinds: list[str]) -> None:
    mk = {
        "pass": _cr(CheckStatus.PASS, Severity.INFO),
        "warn": _cr(CheckStatus.FAIL, Severity.WARNING),
        "crit": _cr(CheckStatus.FAIL, Severity.CRITICAL),
        "skip": _cr(CheckStatus.SKIPPED, Severity.INFO),
        "skip_req": _cr(CheckStatus.SKIPPED, Severity.INFO, required=True),
    }
    status = overall_status(mk[k] for k in kinds)
    if "crit" in kinds:
        assert status is QualityStatus.INVALID
    elif "warn" in kinds:
        assert status is QualityStatus.WARNING
    elif "skip_req" in kinds:
        assert status is QualityStatus.INSUFFICIENT_INFORMATION
    else:
        assert status is QualityStatus.VALID

import numpy as np
import pytest
from scipy import stats

from experimentlab.contracts import AssumptionStatus, Severity, Sidedness
from experimentlab.stats import (
    adjust_p_values,
    bootstrap_ci,
    hodges_lehmann,
    mann_whitney_test,
    nonparametric,
    permutation_test,
    relative_lift_delta,
    t_test,
)


def test_missing_values_excluded_and_reported() -> None:
    r = t_test([1.0, 2.0, np.nan, 3.0], [2.0, 3.0, 4.0, np.nan, np.nan])
    assert r.arms[0].n == 3
    assert r.arms[1].n == 3
    assert any("control=1, treatment=2" in w for w in r.warnings)


def test_input_validation() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        t_test([1.0], [1.0, 2.0])
    with pytest.raises(ValueError, match="infinite"):
        t_test([1.0, np.inf], [1.0, 2.0])
    with pytest.raises(ValueError, match="statistic"):
        bootstrap_ci([1, 2, 3], [2, 3, 4], statistic="nope", seed=1)
    with pytest.raises(ValueError, match="n_resamples"):
        bootstrap_ci([1, 2, 3], [2, 3, 4], n_resamples=10, seed=1)
    with pytest.raises(ValueError, match="zero"):
        bootstrap_ci([0.0, 0.0, 0.0], [2, 3, 4], statistic="relative_lift", seed=1)
    with pytest.raises(ValueError, match="n_resamples"):
        permutation_test([1, 2], [3, 4], n_resamples=10, seed=1)


def test_zero_variance_t_test() -> None:
    with pytest.warns(RuntimeWarning, match="Precision loss"):
        r = t_test([1.0, 1.0, 1.0], [1.0, 1.0, 1.0])
    assert r.p_value is None
    assert any("Zero variance" in w for w in r.warnings)


def test_zero_control_mean_relative_lift() -> None:
    rel, ci, w = relative_lift_delta(
        np.array([0.0, 0.0]), np.array([1.0, 2.0]), 0.05, Sidedness.TWO_SIDED
    )
    assert rel is None
    assert ci is None
    assert w


def test_imprecise_control_mean_warns() -> None:
    r = t_test([0.1, -0.1, 0.2, -0.15, 0.05], [1.0, 2.0, 1.5, 1.2, 0.9])
    assert any("delta-method" in w for w in r.warnings)


def test_skewed_small_sample_flags_assumption() -> None:
    rng = np.random.default_rng(0)
    r = t_test(rng.lognormal(0, 2, 25), rng.lognormal(0, 2, 25))
    assert r.assumptions[1].status is AssumptionStatus.UNCERTAIN
    assert r.method.id == "welch_t"
    s = t_test(rng.normal(size=50), rng.normal(size=50), equal_variances=True)
    assert s.method.id == "student_t"
    assert s.confidence_interval is not None
    assert s.confidence_interval.method == "student_t"


def test_skewness_diagnostic_severity() -> None:
    rng = np.random.default_rng(5)
    r = t_test(rng.lognormal(0, 2, 200), rng.normal(size=200))
    sev = {d.id: d.severity for d in r.diagnostics}
    assert sev["skewness_control"] is Severity.WARNING


def test_hodges_lehmann_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(nonparametric, "MAX_PAIRS_HL", 10)
    assert hodges_lehmann(np.arange(5.0), np.arange(5.0), 0.05) is None
    r = mann_whitney_test(np.arange(5.0), np.arange(5.0) + 1)
    assert r.confidence_interval is None
    assert any("Hodges" in w for w in r.warnings)


def test_mann_whitney_ties_and_missing() -> None:
    r = mann_whitney_test([1, 1, 1, 2, np.nan], [1, 2, 2, 2, 2])
    assert any("ties" in w.lower() for w in r.warnings)
    assert any("missing" in w for w in r.warnings)


def test_bootstrap_median_and_percentile() -> None:
    rng = np.random.default_rng(2)
    r = bootstrap_ci(
        rng.normal(size=100),
        rng.normal(1, size=100),
        statistic="median_difference",
        method="percentile",
        n_resamples=1000,
        seed=1,
        practical_threshold=0.2,
    )
    assert r.p_value is None
    assert r.confidence_interval is not None
    assert r.confidence_interval.method == "bootstrap_percentile"


def test_bootstrap_degenerate_warns() -> None:
    with (
        pytest.warns(RuntimeWarning, match="invalid value"),
        pytest.warns(stats.DegenerateDataWarning, match="BCa"),
    ):
        r = bootstrap_ci([1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0], n_resamples=1000, seed=1)
    assert r.warnings


def test_multiple_testing_validation() -> None:
    with pytest.raises(ValueError, match="unknown"):
        adjust_p_values([0.1], "sidak")
    with pytest.raises(ValueError, match="non-empty"):
        adjust_p_values([], "holm")
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        adjust_p_values([1.2], "holm")
    with pytest.raises(ValueError, match="labels"):
        adjust_p_values([0.1, 0.2], "holm", labels=["a"])
    r = adjust_p_values([0.01, 0.02], "bh", labels=["m1", "m2"])
    assert r.labels == ("m1", "m2")
    assert r.error_rate == "FDR"


def test_bootstrap_skewed_small_n_warning() -> None:
    rng = np.random.default_rng(4)
    r = bootstrap_ci(
        rng.lognormal(0, 1.0, 200), rng.lognormal(0, 1.0, 200), n_resamples=1000, seed=1
    )
    assert any("under-cover" in w for w in r.warnings)

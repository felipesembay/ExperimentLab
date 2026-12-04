"""Monte Carlo validation (docs/statistics/validation-protocol.md).

Acceptance bands were fixed before running. Seeds are fixed; a failing band must
never be "fixed" by changing the seed.

- ``mc and fast``: R = 4,000 (per-PR subset, ≤ 60 s with parallel workers).
- ``mc`` only: R = 20,000 or expensive scenarios (nightly/manual).
"""

import os

import numpy as np
import pytest

from experimentlab.contracts import MonteCarloEstimate, SimulationResult
from experimentlab.power import sample_size_two_means, sample_size_two_proportions
from experimentlab.simulation import (
    BinaryScenario,
    ContinuousScenario,
    acceptance_band,
    binary_two_arm,
    clustered_naive_simulation,
    peeking_simulation,
    run_monte_carlo,
    summarize_rate,
)
from experimentlab.stats import BinaryArm, adjust_p_values, two_proportion_ztest

N_JOBS = min(8, os.cpu_count() or 1)
R_FAST = 4_000
R_FULL = 20_000
POWER_FORMULA_TOL = 0.015  # protocol §2: approximate power formulas


def _est(res: SimulationResult, name: str) -> MonteCarloEstimate:
    return next(e for e in res.estimates if e.name == name)


def _assert_in_band(value: float, target: float, reps: int) -> None:
    lo, hi = acceptance_band(target, reps)
    assert lo <= value <= hi, f"{value:.4f} outside [{lo:.4f}, {hi:.4f}] (target {target})"


# ---------------------------------------------------------------- binary z-test
@pytest.mark.mc
@pytest.mark.fast
@pytest.mark.parametrize(("ci_method", "seed"), [("wald", 101), ("newcombe", 102)])
def test_ztest_type_i_and_coverage_fast(ci_method: str, seed: int) -> None:
    res = BinaryScenario(2000, 2000, 0.10, ci_method=ci_method).run(R_FAST, seed, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FAST)
    _assert_in_band(_est(res, "ci_coverage").estimate, 0.95, R_FAST)
    bias = _est(res, "bias")
    assert bias.lower_band is not None
    assert bias.upper_band is not None
    assert bias.lower_band <= 0.0 <= bias.upper_band or abs(bias.estimate) < 3 * (
        bias.mc_standard_error or 0
    )


@pytest.mark.mc
def test_ztest_type_i_and_coverage_full_unbalanced() -> None:
    res = BinaryScenario(9000, 1000, 0.10).run(R_FULL, 103, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FULL)
    _assert_in_band(_est(res, "ci_coverage").estimate, 0.95, R_FULL)


@pytest.mark.mc
@pytest.mark.fast
def test_ztest_power_at_designed_sample_size() -> None:
    design = sample_size_two_proportions(0.10, 0.02)
    res = BinaryScenario(design.n_control, design.n_treatment, 0.10, effect=0.02).run(
        R_FAST, 104, N_JOBS, target_rejection=0.8
    )
    lo, _ = acceptance_band(0.8, R_FAST)
    tol = max(POWER_FORMULA_TOL, 0.8 - lo)
    assert abs(_est(res, "rejection_rate").estimate - 0.8) <= tol


@pytest.mark.mc
def test_rare_events_newcombe_conservative() -> None:
    """Protocol §5 (2026-12-03): Newcombe is conservative for rare events (p_C = 0.01, n = 200).

    The original hypothesis (Wald under-covers at p = 0.005 with effect 0) was a flawed
    design: degenerate [0, 0] intervals trivially cover a zero effect. Wald coverage is
    recorded, not asserted.
    """
    newc = BinaryScenario(200, 200, 0.01, effect=0.01, ci_method="newcombe").run(
        R_FAST, 105, N_JOBS
    )
    cov_n = _est(newc, "ci_coverage").estimate
    lo, _ = acceptance_band(0.95, R_FAST)
    assert cov_n >= lo


# ------------------------------------------------------------- continuous tests
@pytest.mark.mc
@pytest.mark.fast
def test_welch_controls_type_i_under_heteroscedasticity() -> None:
    res = ContinuousScenario(200, 50, sd_ratio=3.0, method="welch").run(R_FAST, 201, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FAST)
    _assert_in_band(_est(res, "ci_coverage").estimate, 0.95, R_FAST)


@pytest.mark.mc
@pytest.mark.fast
def test_student_fails_under_heteroscedasticity_documented() -> None:
    """Documented failure: Student t with unequal n and variances (small arm noisier)."""
    res = ContinuousScenario(200, 50, sd_ratio=3.0, method="student").run(R_FAST, 202, N_JOBS)
    assert _est(res, "rejection_rate").estimate > 0.08


@pytest.mark.mc
@pytest.mark.fast
def test_welch_power_at_designed_sample_size() -> None:
    design = sample_size_two_means(0.3, 1.0, sd_treatment=1.5)
    res = ContinuousScenario(
        design.n_control, design.n_treatment, effect=0.3, sd_ratio=1.5, method="welch"
    ).run(R_FAST, 203, N_JOBS, target_rejection=0.8)
    lo, _ = acceptance_band(0.8, R_FAST)
    assert abs(_est(res, "rejection_rate").estimate - 0.8) <= max(POWER_FORMULA_TOL, 0.8 - lo)


@pytest.mark.mc
def test_welch_type_i_full() -> None:
    res = ContinuousScenario(500, 500, method="welch").run(R_FULL, 204, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FULL)
    _assert_in_band(_est(res, "ci_coverage").estimate, 0.95, R_FULL)


@pytest.mark.mc
def test_mann_whitney_type_i_skewed() -> None:
    res = ContinuousScenario(
        300, 300, distribution="lognormal", mean=10.0, lognormal_sigma=1.5, method="mann_whitney"
    ).run(R_FAST, 205, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FAST)


@pytest.mark.mc
def test_welch_skewed_large_n_type_i() -> None:
    res = ContinuousScenario(
        2000, 2000, distribution="lognormal", mean=10.0, lognormal_sigma=1.0, method="welch"
    ).run(R_FAST, 206, N_JOBS)
    _assert_in_band(_est(res, "rejection_rate").estimate, 0.05, R_FAST)


@pytest.mark.mc
def test_bootstrap_bca_undercovers_skewed_n200_documented() -> None:
    """Protocol §5 (2026-12-03): pre-registered band [0.93, 0.96] FAILED (observed ≈ 0.924).

    Kept as a characterization test of the documented limitation.
    """
    res = ContinuousScenario(
        200,
        200,
        distribution="lognormal",
        mean=10.0,
        lognormal_sigma=1.0,
        effect=1.0,
        method="bootstrap_bca",
    ).run(2000, 207, N_JOBS)
    assert _est(res, "ci_coverage").estimate < 0.95


@pytest.mark.mc
def test_welch_coverage_same_skewed_scenario() -> None:
    res = ContinuousScenario(
        200,
        200,
        distribution="lognormal",
        mean=10.0,
        lognormal_sigma=1.0,
        effect=1.0,
        method="welch",
    ).run(R_FULL, 209, N_JOBS)
    _assert_in_band(_est(res, "ci_coverage").estimate, 0.95, R_FULL)


@pytest.mark.mc
def test_bootstrap_bca_coverage_skewed_n1000() -> None:
    """Pre-registered 2026-12-03 before running (protocol §5): band [0.9223, 0.9677]."""
    res = ContinuousScenario(
        1000,
        1000,
        distribution="lognormal",
        mean=10.0,
        lognormal_sigma=1.0,
        effect=1.0,
        method="bootstrap_bca",
    ).run(10_000, 208, N_JOBS)
    cov = _est(res, "ci_coverage").estimate
    print(f"BCa coverage n=1000: {cov:.4f}")
    assert 0.9223 <= cov <= 0.9677, cov


# --------------------------------------------------------- design misuse demos
@pytest.mark.mc
@pytest.mark.fast
def test_peeking_inflates_type_i() -> None:
    res = peeking_simulation(1000, 10, replications=R_FAST, seed=301, n_jobs=N_JOBS)
    assert _est(res, "type_i_error_any_look").estimate > 0.08
    _assert_in_band(_est(res, "type_i_error_final_only").estimate, 0.05, R_FAST)


@pytest.mark.mc
@pytest.mark.fast
def test_ignoring_clusters_inflates_type_i() -> None:
    res = clustered_naive_simulation(20, 50, 0.05, replications=2000, seed=302, n_jobs=N_JOBS)
    assert _est(res, "type_i_error").estimate > 0.15


# --------------------------------------------------------------- multiplicity
def _rep_three_arm_holm(rng: np.random.Generator) -> dict[str, float]:
    d1 = binary_two_arm(rng, 3000, 3000, 0.1, 0.0)
    t2 = (rng.random(3000) < 0.1).astype(float)
    c = BinaryArm("c", int(d1.control.sum()), 3000)
    ps = [
        two_proportion_ztest(c, BinaryArm("t1", int(d1.treatment.sum()), 3000)).p_value,
        two_proportion_ztest(c, BinaryArm("t2", int(t2.sum()), 3000)).p_value,
    ]
    raw_any = float(any(p is not None and p <= 0.05 for p in ps))
    holm = adjust_p_values([p if p is not None else 1.0 for p in ps], "holm")
    return {"raw_fwer": raw_any, "holm_fwer": float(any(holm.reject))}


@pytest.mark.mc
@pytest.mark.fast
def test_holm_controls_fwer_three_arms() -> None:
    recs = run_monte_carlo(_rep_three_arm_holm, R_FAST, 401, N_JOBS)
    holm = summarize_rate("holm", [r["holm_fwer"] for r in recs], 0.05)
    raw = summarize_rate("raw", [r["raw_fwer"] for r in recs])
    assert holm.upper_band is not None
    assert holm.estimate <= holm.upper_band  # FWER ≤ α (up to MC error)
    assert raw.estimate > 0.07  # unadjusted family-wise error exceeds α


@pytest.mark.mc
def test_reproducible_across_worker_counts() -> None:
    a = BinaryScenario(500, 500, 0.2).run(400, 9, n_jobs=1)
    b = BinaryScenario(500, 500, 0.2).run(400, 9, n_jobs=4)
    assert a.estimates == b.estimates

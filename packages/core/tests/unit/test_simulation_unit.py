"""Simulation generators and Monte Carlo runner (unit level; validation lives in montecarlo/)."""

import numpy as np
import pytest

from experimentlab.simulation import (
    BinaryScenario,
    ContinuousScenario,
    acceptance_band,
    binary_two_arm,
    clustered_naive_simulation,
    clustered_two_arm,
    contaminate_outliers,
    continuous_two_arm,
    mcar_missing,
    peeking_simulation,
    run_monte_carlo,
    summarize_mean,
    summarize_rate,
)


def test_binary_generator_moments_and_labels() -> None:
    d = binary_two_arm(np.random.default_rng(0), 200_000, 200_000, 0.1, 0.02)
    assert d.synthetic
    assert d.control.mean() == pytest.approx(0.10, abs=0.003)
    assert d.treatment.mean() == pytest.approx(0.12, abs=0.003)
    with pytest.raises(ValueError, match="proportions"):
        binary_two_arm(np.random.default_rng(0), 10, 10, 0.95, 0.1)


@pytest.mark.parametrize("dist", ["normal", "lognormal", "poisson"])
def test_continuous_generators_true_mean_difference(dist: str) -> None:
    d = continuous_two_arm(
        np.random.default_rng(1),
        300_000,
        300_000,
        distribution=dist,
        mean=5.0,
        sd=2.0,  # type: ignore[arg-type]
        effect=0.5,
        sd_ratio=1.5 if dist != "poisson" else 1.0,
    )
    assert d.treatment.mean() - d.control.mean() == pytest.approx(0.5, abs=0.05)


def test_generator_validation() -> None:
    rng = np.random.default_rng(0)
    with pytest.raises(ValueError, match="mean > 0"):
        continuous_two_arm(rng, 10, 10, distribution="lognormal", mean=0.0)
    with pytest.raises(ValueError, match="distribution"):
        continuous_two_arm(rng, 10, 10, distribution="cauchy")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="fraction"):
        contaminate_outliers(rng, np.ones(3), 2.0)
    with pytest.raises(ValueError, match="fraction"):
        mcar_missing(rng, np.ones(3), 1.0)
    with pytest.raises(ValueError, match="icc"):
        clustered_two_arm(rng, 5, 5, icc=1.0)


def test_outliers_and_missing() -> None:
    rng = np.random.default_rng(2)
    y = np.ones(100_000)
    o = contaminate_outliers(rng, y, 0.01, 100.0)
    assert (o == 100.0).mean() == pytest.approx(0.01, abs=0.002)
    assert y.max() == 1.0  # input untouched
    m = mcar_missing(rng, y, 0.1)
    assert np.isnan(m).mean() == pytest.approx(0.1, abs=0.005)


def test_clustered_icc() -> None:
    d, ids_c, ids_t = clustered_two_arm(np.random.default_rng(3), 2000, 20, icc=0.2, effect=1.0)
    assert len(set(ids_c) & set(ids_t)) == 0
    means = d.control.reshape(2000, 20).mean(axis=1)
    # Var(cluster mean) = icc + (1 - icc)/m
    assert means.var() == pytest.approx(0.2 + 0.8 / 20, rel=0.1)


def _rep(rng: np.random.Generator) -> dict[str, float]:
    return {"x": float(rng.random())}


def test_run_monte_carlo_reproducible_and_ordered() -> None:
    a = run_monte_carlo(_rep, 50, seed=1)
    b = run_monte_carlo(_rep, 50, seed=1, n_jobs=3)
    assert a == b
    with pytest.raises(ValueError, match="replications"):
        run_monte_carlo(_rep, 0, 1)
    with pytest.raises(ValueError, match="n_jobs"):
        run_monte_carlo(_rep, 1, 1, n_jobs=0)


def test_summaries() -> None:
    r = summarize_rate("r", [1, 0, 0, 0, float("nan")], target=0.25)
    assert r.estimate == 0.25
    assert r.lower_band is not None
    assert r.lower_band < 0.25 < (r.upper_band or 0)
    m = summarize_mean("m", [1.0, 2.0, 3.0], target=2.0)
    assert m.estimate == 2.0
    assert summarize_mean("m", [1.0, 3.0]).lower_band is None
    with pytest.raises(ValueError, match="no finite"):
        summarize_rate("r", [float("nan")])
    with pytest.raises(ValueError, match="at least 2"):
        summarize_mean("m", [1.0])
    lo, hi = acceptance_band(0.05, 20_000)
    assert (round(lo, 4), round(hi, 4)) == (0.0454, 0.0546)  # protocol §2 table
    with pytest.raises(ValueError, match="target"):
        acceptance_band(1.5, 10)


def test_scenarios_smoke() -> None:
    b = BinaryScenario(200, 200, 0.3).run(30, 1)
    assert b.synthetic
    assert {e.name for e in b.estimates} == {"rejection_rate", "ci_coverage", "bias", "rmse"}
    for method in ("welch", "student", "mann_whitney", "bootstrap_bca"):
        c = ContinuousScenario(50, 50, method=method).run(5, 2)
        assert c.scenario == f"continuous_{method}"
    with pytest.raises(ValueError, match="method"):
        ContinuousScenario(10, 10, method="nope").run(1, 1)
    p = peeking_simulation(100, 3, replications=10, seed=1)
    assert p.parameters["looks"] == 3
    k = clustered_naive_simulation(4, 5, 0.1, replications=5, seed=1)
    assert k.estimates[0].name == "type_i_error"

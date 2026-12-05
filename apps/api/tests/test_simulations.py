"""Synthetic bounded adapters preserve the validated engine's seeded outputs."""

import pytest
from pydantic import ValidationError

from experimentlab.simulation import BinaryScenario, ContinuousScenario, peeking_simulation
from experimentlab_api.simulations.compute import execute, scenario_parameters
from experimentlab_api.simulations.models import REQUEST, BinarySimulation, PeekingSimulation


@pytest.mark.parametrize("scenario", ["binary", "continuous", "peeking"])
def test_seeded_adapter_matches_engine(scenario: str) -> None:
    request = REQUEST.validate_python({"scenario": scenario, "replications": 100, "seed": 42})
    params = scenario_parameters(request)
    if scenario == "binary":
        expected = BinaryScenario(**params).run(100, 42, n_jobs=1)
    elif scenario == "continuous":
        expected = ContinuousScenario(**params).run(100, 42, n_jobs=1)
    else:
        expected = peeking_simulation(**params, replications=100, seed=42, n_jobs=1)
    output = execute(request, {"synthetic": True})
    assert output.result == expected
    assert output.classification == "synthetic"
    assert output.confirmatory is False
    assert output.warnings


@pytest.mark.parametrize(
    "patch",
    [
        {"replications": 99},
        {"replications": 20001},
        {"replications": True},
        {"seed": -1},
        {"seed": 2**63},
        {"alpha": 0},
        {"alpha": float("nan")},
        {"n_control": 29},
        {"n_treatment": 10001},
        {"baseline": 0},
        {"baseline": 1},
        {"effect": 1},
        {"effect": -0.1},
        {"effect": float("inf")},
        {"n_control": 10000, "replications": 1000},
        {"owner_id": "forged"},
        {"scenario": "continuous", "distribution": "poisson", "effect": -1},
        {"scenario": "continuous", "distribution": "lognormal", "mean": 0},
        {"scenario": "continuous", "distribution": "poisson", "sd_ratio": 2},
        {"scenario": "continuous", "distribution": "poisson", "sd": 2},
        {"scenario": "continuous", "lognormal_sigma": 2},
        {"scenario": "continuous", "method": "mann_whitney"},
        {"scenario": "peeking", "n_per_arm": 100, "looks": 5},
        {"scenario": "peeking", "replications": 10000, "looks": 20},
    ],
)
def test_invalid_and_over_budget_requests(patch: dict) -> None:
    with pytest.raises(ValidationError):
        REQUEST.validate_python({"scenario": "binary", **patch})


def test_rare_treatment_and_first_look_warnings() -> None:
    for request in [
        BinarySimulation(replications=100, baseline=0.5, effect=-0.499),
        PeekingSimulation(replications=100, n_per_arm=300, looks=10, baseline=0.01),
    ]:
        assert any("Rare-event" in w for w in execute(request, {}).warnings)

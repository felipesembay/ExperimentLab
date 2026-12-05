"""Invoke existing scenarios; never synthesize statistical outputs in an adapter."""

from typing import Any

from experimentlab.simulation import BinaryScenario, ContinuousScenario, peeking_simulation
from experimentlab_api.simulations.models import (
    BinarySimulation,
    ContinuousSimulation,
    PeekingSimulation,
    SimulationOutput,
    SimulationRequest,
)


def scenario_parameters(request: SimulationRequest) -> dict[str, Any]:
    values = request.model_dump(exclude={"scenario", "replications", "seed"})
    if isinstance(request, BinarySimulation):
        values["p_control"] = values.pop("baseline")
    if isinstance(request, PeekingSimulation):
        values["p_control"] = values.pop("baseline")
    return values


def execute(request: SimulationRequest, provenance: dict[str, Any]) -> SimulationOutput:
    values = scenario_parameters(request)
    if isinstance(request, BinarySimulation):
        result = BinaryScenario(**values).run(request.replications, request.seed, n_jobs=1)
    elif isinstance(request, ContinuousSimulation):
        result = ContinuousScenario(**values).run(request.replications, request.seed, n_jobs=1)
    else:
        result = peeking_simulation(
            **values, replications=request.replications, seed=request.seed, n_jobs=1
        )
    warnings = [
        "Synthetic Monte Carlo output; not experimental evidence or a release decision.",
        "Monte Carlo target bands are validation tolerances, not effect confidence intervals.",
        "Zero estimated Monte Carlo SE at a rate of 0 or 1 does not establish certainty.",
    ]
    if isinstance(request, BinarySimulation | PeekingSimulation):
        n = (
            request.n_control
            if isinstance(request, BinarySimulation)
            else request.n_per_arm // request.looks
        )
        p = request.baseline
        if n * min(p, 1 - p) < 10 or (
            isinstance(request, BinarySimulation)
            and request.n_treatment * min(p + request.effect, 1 - p - request.effect) < 10
        ):
            warnings.append(
                "Rare-event/small-count approximation: rejection and intervals may be unreliable."
            )
    if isinstance(request, ContinuousSimulation):
        if request.method == "student":
            warnings.append(
                "Student inference assumes equal variances; simulations retain this assumption."
            )
        if request.distribution != "normal":
            warnings.append(
                "Non-normal generator: finite-sample interval behavior is being illustrated."
            )
    return SimulationOutput(
        parameters=request, result=result, provenance=provenance, warnings=tuple(warnings)
    )

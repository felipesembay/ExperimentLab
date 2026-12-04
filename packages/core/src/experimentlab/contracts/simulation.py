"""Simulation / Monte Carlo result contract."""

from pydantic import Field

from experimentlab.contracts._base import FrozenModel


class MonteCarloEstimate(FrozenModel):
    name: str
    estimate: float
    mc_standard_error: float | None = Field(default=None, ge=0.0)
    target: float | None = None
    lower_band: float | None = None
    upper_band: float | None = None


class SimulationResult(FrozenModel):
    scenario: str
    replications: int = Field(ge=1)
    seed: int
    synthetic: bool = True
    parameters: dict[str, object]
    estimates: tuple[MonteCarloEstimate, ...]
    notes: tuple[str, ...] = ()

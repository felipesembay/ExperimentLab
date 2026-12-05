"""Closed simulation inputs with sample/test budgets and no data/path capabilities."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import Field, TypeAdapter, model_validator

from experimentlab.contracts import SimulationResult
from experimentlab_api.runs.models import Contract

Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Count = Annotated[int, Field(strict=True, ge=30, le=10000)]
Probability = Annotated[float, Field(strict=True, gt=0, lt=1, allow_inf_nan=False)]


class SimulationBase(Contract):
    replications: int = Field(default=200, ge=100, le=20000, strict=True)
    seed: int = Field(default=0, ge=0, le=2**63 - 1, strict=True)
    alpha: float = Field(default=0.05, ge=1e-6, le=0.2, strict=True, allow_inf_nan=False)

    def budget(self, units: int) -> None:
        if units * self.replications > 5000000:
            raise ValueError("Simulation exceeds sample budget")


class BinarySimulation(SimulationBase):
    scenario: Literal["binary"] = "binary"
    n_control: Count = 100
    n_treatment: Count = 100
    baseline: Probability = 0.1
    effect: Number = 0.0
    ci_method: Literal["newcombe", "wald"] = "newcombe"

    @model_validator(mode="after")
    def valid_design(self) -> "BinarySimulation":
        self.budget(self.n_control + self.n_treatment)
        if not 0 < self.baseline + self.effect < 1:
            raise ValueError("Treatment probability must be in (0,1)")
        return self


class ContinuousSimulation(SimulationBase):
    scenario: Literal["continuous"] = "continuous"
    n_control: Count = 100
    n_treatment: Count = 100
    distribution: Literal["normal", "lognormal", "poisson"] = "normal"
    mean: Number = Field(default=1.0, ge=-1e6, le=1e6)
    sd: Number = Field(default=1.0, gt=0, le=1e6)
    sd_ratio: Number = Field(default=1.0, ge=0.05, le=20)
    lognormal_sigma: Number = Field(default=1.0, ge=0.05, le=2)
    effect: Number = Field(default=0.0, ge=-1e6, le=1e6)
    method: Literal["welch", "student"] = "welch"

    @model_validator(mode="after")
    def valid_design(self) -> "ContinuousSimulation":
        self.budget(self.n_control + self.n_treatment)
        if self.distribution == "lognormal" and self.mean <= 0:
            raise ValueError("Lognormal mean must be positive")
        if self.distribution == "poisson" and (self.mean <= 0 or self.mean + self.effect <= 0):
            raise ValueError("Poisson means must be positive")
        if self.distribution != "normal" and self.sd != 1:
            raise ValueError("SD is a normal-generator parameter")
        if self.distribution == "poisson" and self.sd_ratio != 1:
            raise ValueError("Poisson variance is set by its mean")
        if self.distribution != "lognormal" and self.lognormal_sigma != 1:
            raise ValueError("Log-scale sigma is a lognormal parameter")
        return self


class PeekingSimulation(SimulationBase):
    scenario: Literal["peeking"] = "peeking"
    n_per_arm: Count = 1000
    looks: int = Field(default=5, ge=2, le=20, strict=True)
    baseline: Probability = 0.1

    @model_validator(mode="after")
    def valid_design(self) -> "PeekingSimulation":
        self.budget(self.n_per_arm * 2)
        if self.n_per_arm // self.looks < 30 or self.looks * self.replications > 100000:
            raise ValueError("Peeking exceeds look budget or early looks are too small")
        return self


SimulationRequest = Annotated[
    BinarySimulation | ContinuousSimulation | PeekingSimulation, Field(discriminator="scenario")
]
REQUEST = TypeAdapter(SimulationRequest)


class SimulationOutput(Contract):
    classification: Literal["synthetic"] = "synthetic"
    confirmatory: Literal[False] = False
    parameters: SimulationRequest
    result: SimulationResult
    provenance: dict[str, Any]
    warnings: tuple[str, ...] = ()


class SimulationView(Contract):
    id: UUID
    classification: Literal["synthetic"] = "synthetic"
    confirmatory: Literal[False] = False
    status: Literal["queued", "running", "succeeded", "failed"]
    parameters: SimulationRequest
    input_hash: str
    result: SimulationOutput | None
    error_code: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

"""Synthetic data generation and Monte Carlo validation (all outputs are synthetic)."""

from experimentlab.simulation.generators import (
    SyntheticTwoArm,
    binary_two_arm,
    clustered_two_arm,
    contaminate_outliers,
    continuous_two_arm,
    mcar_missing,
)
from experimentlab.simulation.montecarlo import (
    acceptance_band,
    run_monte_carlo,
    summarize_mean,
    summarize_rate,
)
from experimentlab.simulation.scenarios import (
    BinaryScenario,
    ContinuousScenario,
    clustered_naive_simulation,
    peeking_simulation,
)

__all__ = [
    "BinaryScenario",
    "ContinuousScenario",
    "SyntheticTwoArm",
    "acceptance_band",
    "binary_two_arm",
    "clustered_naive_simulation",
    "clustered_two_arm",
    "contaminate_outliers",
    "continuous_two_arm",
    "mcar_missing",
    "peeking_simulation",
    "run_monte_carlo",
    "summarize_mean",
    "summarize_rate",
]

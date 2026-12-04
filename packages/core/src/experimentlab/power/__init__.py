"""Prospective power analysis. Observed (post-hoc) power is intentionally not provided."""

from experimentlab.power.cluster import apply_design_effect, design_effect
from experimentlab.power.curves import (
    duration_vs_traffic,
    power_vs_effect_means,
    power_vs_sample_size_proportions,
    sample_size_vs_mde_means,
    sample_size_vs_mde_proportions,
)
from experimentlab.power.duration import experiment_duration
from experimentlab.power.means import mde_two_means, power_two_means, sample_size_two_means
from experimentlab.power.multi_arm import (
    sample_size_multi_arm_means,
    sample_size_multi_arm_proportions,
    sqrt_m_allocation_ratio,
)
from experimentlab.power.proportions import (
    mde_two_proportions,
    power_two_proportions,
    sample_size_two_proportions,
)

__all__ = [
    "apply_design_effect",
    "design_effect",
    "duration_vs_traffic",
    "experiment_duration",
    "mde_two_means",
    "mde_two_proportions",
    "power_two_means",
    "power_two_proportions",
    "power_vs_effect_means",
    "power_vs_sample_size_proportions",
    "sample_size_multi_arm_means",
    "sample_size_multi_arm_proportions",
    "sample_size_two_means",
    "sample_size_two_proportions",
    "sample_size_vs_mde_means",
    "sample_size_vs_mde_proportions",
    "sqrt_m_allocation_ratio",
]

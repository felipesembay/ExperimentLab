"""Cluster-randomized designs: design effect (docs/statistics/power-analysis.md §4)."""

import math

from experimentlab.contracts import PowerResult
from experimentlab.power._common import ceil_int

MIN_CLUSTERS_PER_ARM = 20


def design_effect(mean_cluster_size: float, icc: float, cv_cluster_size: float = 0.0) -> float:
    """DEFF = 1 + ((CV^2 + 1) * m - 1) * ICC; reduces to 1 + (m - 1) ICC when CV = 0."""
    if mean_cluster_size < 1:
        raise ValueError("mean_cluster_size must be >= 1")
    if not 0.0 <= icc <= 1.0:
        raise ValueError("icc must be in [0, 1]")
    if cv_cluster_size < 0:
        raise ValueError("cv_cluster_size must be >= 0")
    return 1.0 + ((cv_cluster_size**2 + 1.0) * mean_cluster_size - 1.0) * icc


def apply_design_effect(
    result: PowerResult,
    mean_cluster_size: float,
    icc: float,
    cv_cluster_size: float = 0.0,
) -> PowerResult:
    """Inflate an individually-randomized sample size for cluster randomization."""
    deff = design_effect(mean_cluster_size, icc, cv_cluster_size)
    n_c = ceil_int(result.n_control * deff)
    n_t = ceil_int(result.n_treatment * deff)
    clusters_c = math.ceil(n_c / mean_cluster_size)
    clusters_t = math.ceil(n_t / mean_cluster_size)
    warnings = list(result.warnings)
    if min(clusters_c, clusters_t) < MIN_CLUSTERS_PER_ARM:
        warnings.append(
            f"Fewer than {MIN_CLUSTERS_PER_ARM} clusters per arm: normal approximations and "
            "cluster-robust standard errors can be unreliable; consider small-sample "
            "corrections or simulation-based power."
        )
    n_comparisons = result.n_arms - 1
    return result.model_copy(
        update={
            "method": result.method + "+design_effect",
            "n_control": n_c,
            "n_treatment": n_t,
            "n_total": n_c + n_comparisons * n_t,
            "design_effect": deff,
            "clusters_control": clusters_c,
            "clusters_treatment": clusters_t,
            "assumptions": (
                *result.assumptions,
                f"Cluster randomization with mean cluster size {mean_cluster_size}, "
                f"ICC {icc}, CV of cluster size {cv_cluster_size}.",
                "Analysis must account for clustering (cluster-robust SE or cluster-level).",
            ),
            "warnings": tuple(warnings),
        }
    )

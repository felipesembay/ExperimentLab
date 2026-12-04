"""Synthetic experiment data generators with known ground truth.

All generators take an explicit ``numpy.random.Generator``; data produced here is
synthetic and must be labelled as such wherever it is stored or displayed.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

Vec = NDArray[np.float64]
Distribution = Literal["normal", "lognormal", "poisson"]


@dataclass(frozen=True, slots=True)
class SyntheticTwoArm:
    control: Vec
    treatment: Vec
    true_effect: float  # true difference of population means, T − C
    true_control_mean: float
    synthetic: bool = True


def binary_two_arm(
    rng: np.random.Generator, n_control: int, n_treatment: int, p_control: float, effect: float
) -> SyntheticTwoArm:
    """Bernoulli outcomes with p_T = p_C + effect."""
    p_t = p_control + effect
    if not (0 <= p_control <= 1 and 0 <= p_t <= 1):
        raise ValueError("proportions must lie in [0, 1]")
    return SyntheticTwoArm(
        control=(rng.random(n_control) < p_control).astype(float),
        treatment=(rng.random(n_treatment) < p_t).astype(float),
        true_effect=effect,
        true_control_mean=p_control,
    )


def continuous_two_arm(
    rng: np.random.Generator,
    n_control: int,
    n_treatment: int,
    *,
    distribution: Distribution = "normal",
    mean: float = 0.0,
    sd: float = 1.0,
    effect: float = 0.0,
    sd_ratio: float = 1.0,
    lognormal_sigma: float = 1.0,
) -> SyntheticTwoArm:
    """Continuous outcomes; ``effect`` is the true difference in population means.

    normal: N(mean, sd²) vs N(mean + effect, (sd·sd_ratio)²).
    lognormal: control = exp(N(μ, σ²)) scaled so E[Y_C] = mean; treatment adds
      ``effect`` as an additive shift (keeps the skewed shape; true mean diff = effect).
    poisson: Poisson(mean) vs Poisson(mean + effect).
    """
    if distribution == "normal":
        c = rng.normal(mean, sd, n_control)
        t = rng.normal(mean + effect, sd * sd_ratio, n_treatment)
    elif distribution == "lognormal":
        if mean <= 0:
            raise ValueError("lognormal requires mean > 0")
        mu = np.log(mean) - lognormal_sigma**2 / 2
        c = rng.lognormal(mu, lognormal_sigma, n_control)
        t = rng.lognormal(mu, lognormal_sigma, n_treatment) * sd_ratio
        # Scaling by sd_ratio changes the mean; re-center so the true difference is `effect`.
        t = t - mean * (sd_ratio - 1.0) + effect
    elif distribution == "poisson":
        c = rng.poisson(mean, n_control).astype(float)
        t = rng.poisson(mean + effect, n_treatment).astype(float)
    else:
        raise ValueError(f"unknown distribution {distribution!r}")
    return SyntheticTwoArm(control=c, treatment=t, true_effect=effect, true_control_mean=mean)


def contaminate_outliers(
    rng: np.random.Generator, y: Vec, fraction: float, multiplier: float = 100.0
) -> Vec:
    """Multiply a random ``fraction`` of values by ``multiplier`` (returns a copy)."""
    if not 0 <= fraction <= 1:
        raise ValueError("fraction must be in [0, 1]")
    out = y.copy()
    idx = rng.random(y.size) < fraction
    out[idx] = out[idx] * multiplier
    return out


def mcar_missing(rng: np.random.Generator, y: Vec, fraction: float) -> Vec:
    """Set a random ``fraction`` of values to NaN, missing completely at random."""
    if not 0 <= fraction < 1:
        raise ValueError("fraction must be in [0, 1)")
    out = y.astype(float).copy()
    out[rng.random(y.size) < fraction] = np.nan
    return out


def clustered_two_arm(
    rng: np.random.Generator,
    clusters_per_arm: int,
    cluster_size: int,
    *,
    icc: float,
    effect: float = 0.0,
    sd_total: float = 1.0,
) -> tuple[SyntheticTwoArm, NDArray[np.int64], NDArray[np.int64]]:
    """Cluster-randomized normal outcomes with a random intercept.

    Y = effect·T + u_cluster + e, Var(u) = icc·σ², Var(e) = (1 − icc)·σ².
    Returns the data and cluster ids for control and treatment units.
    """
    if not 0 <= icc < 1:
        raise ValueError("icc must be in [0, 1)")
    sd_u = np.sqrt(icc) * sd_total
    sd_e = np.sqrt(1 - icc) * sd_total

    def arm(shift: float) -> Vec:
        u = np.repeat(rng.normal(0, sd_u, clusters_per_arm), cluster_size)
        return shift + u + rng.normal(0, sd_e, clusters_per_arm * cluster_size)

    ids_c = np.repeat(np.arange(clusters_per_arm), cluster_size)
    ids_t = ids_c + clusters_per_arm
    data = SyntheticTwoArm(
        control=arm(0.0), treatment=arm(effect), true_effect=effect, true_control_mean=0.0
    )
    return data, ids_c, ids_t

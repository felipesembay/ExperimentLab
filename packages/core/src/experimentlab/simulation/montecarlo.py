"""Reproducible Monte Carlo runner.

Each replication gets its own child ``SeedSequence`` spawned from the master seed, so
results are identical regardless of the number of worker processes.
"""

import multiprocessing
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from experimentlab.contracts import MonteCarloEstimate

Replicate = Callable[[np.random.Generator], dict[str, float]]


def _run_chunk(fn: Replicate, seeds: Sequence[np.random.SeedSequence]) -> list[dict[str, float]]:
    return [fn(np.random.default_rng(s)) for s in seeds]


def run_monte_carlo(
    fn: Replicate, replications: int, seed: int, n_jobs: int = 1
) -> list[dict[str, float]]:
    """Run ``fn`` ``replications`` times. ``fn`` must be picklable when ``n_jobs > 1``."""
    if replications < 1:
        raise ValueError("replications must be >= 1")
    if n_jobs < 1:
        raise ValueError("n_jobs must be >= 1")
    children = np.random.SeedSequence(seed).spawn(replications)
    if n_jobs == 1:
        return _run_chunk(fn, children)
    chunks = [children[i::n_jobs] for i in range(n_jobs)]
    # forkserver avoids fork() in a multi-threaded parent (BLAS threads), which can deadlock.
    ctx = multiprocessing.get_context("forkserver")
    with ProcessPoolExecutor(max_workers=n_jobs, mp_context=ctx) as pool:
        parts = list(pool.map(_run_chunk, [fn] * n_jobs, chunks))
    # Restore the original replication order (round-robin split).
    out: list[dict[str, float]] = [{}] * replications
    for j, part in enumerate(parts):
        for i, rec in enumerate(part):
            out[j + i * n_jobs] = rec
    return out


def acceptance_band(target: float, replications: int, k: float = 3.0) -> tuple[float, float]:
    """target ± k·SE for a Monte Carlo proportion (validation protocol §2)."""
    if not 0.0 <= target <= 1.0:
        raise ValueError("target must be in [0, 1]")
    half = k * float(np.sqrt(target * (1.0 - target) / replications))
    return target - half, target + half


def summarize_rate(
    name: str, values: Sequence[float], target: float | None = None, k: float = 3.0
) -> MonteCarloEstimate:
    """Proportion of successes (e.g. rejections) with MC SE and ±k·SE band around target."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    r = arr.size
    if r == 0:
        raise ValueError(f"{name}: no finite values")
    est = float(arr.mean())
    se = float(np.sqrt(est * (1 - est) / r))
    lower = upper = None
    if target is not None:
        lower, upper = acceptance_band(target, r, k)
    return MonteCarloEstimate(
        name=name,
        estimate=est,
        mc_standard_error=se,
        target=target,
        lower_band=lower,
        upper_band=upper,
    )


def summarize_mean(
    name: str, values: Sequence[float], target: float | None = None, k: float = 3.0
) -> MonteCarloEstimate:
    """Mean of a quantity (e.g. estimator error) with MC SE and ±k·SE band around target."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size < 2:
        raise ValueError(f"{name}: need at least 2 finite values")
    est = float(arr.mean())
    se = float(arr.std(ddof=1) / np.sqrt(arr.size))
    lower = upper = None
    if target is not None:
        lower, upper = target - k * se, target + k * se
    return MonteCarloEstimate(
        name=name,
        estimate=est,
        mc_standard_error=se,
        target=target,
        lower_band=lower,
        upper_band=upper,
    )


def rmse(values: Sequence[float]) -> float:
    arr = np.asarray(values, dtype=float)
    return float(np.sqrt(np.nanmean(arr**2)))

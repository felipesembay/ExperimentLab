"""Monte Carlo scenarios validating engine methods against known truth.

Replicate functions are module-level (picklable) and call the *engine's public
functions*, so the validation exercises exactly the code users run.
"""

from dataclasses import dataclass
from functools import partial

import numpy as np

from experimentlab.contracts import ConfidenceInterval, MonteCarloEstimate, SimulationResult
from experimentlab.simulation.generators import (
    Distribution,
    binary_two_arm,
    clustered_two_arm,
    continuous_two_arm,
)
from experimentlab.simulation.montecarlo import (
    rmse,
    run_monte_carlo,
    summarize_mean,
    summarize_rate,
)
from experimentlab.stats import (
    BinaryArm,
    bootstrap_ci,
    mann_whitney_test,
    t_test,
    two_proportion_ztest,
)


def _covers(ci: ConfidenceInterval | None, truth: float) -> float:
    if ci is None or ci.lower is None or ci.upper is None:
        return float("nan")
    return float(ci.lower <= truth <= ci.upper)


def _rep_binary(
    rng: np.random.Generator,
    n_control: int,
    n_treatment: int,
    p_control: float,
    effect: float,
    alpha: float,
    ci_method: str,
) -> dict[str, float]:
    d = binary_two_arm(rng, n_control, n_treatment, p_control, effect)
    c = BinaryArm("c", int(d.control.sum()), n_control)
    t = BinaryArm("t", int(d.treatment.sum()), n_treatment)
    r = two_proportion_ztest(c, t, alpha=alpha, ci_method=ci_method)
    est = t.p - c.p
    return {
        "reject": float(r.p_value is not None and r.p_value <= alpha),
        "covered": _covers(r.confidence_interval, effect),
        "error": est - effect,
    }


def _rep_continuous(
    rng: np.random.Generator,
    n_control: int,
    n_treatment: int,
    distribution: Distribution,
    mean: float,
    sd: float,
    effect: float,
    sd_ratio: float,
    lognormal_sigma: float,
    alpha: float,
    method: str,
) -> dict[str, float]:
    d = continuous_two_arm(
        rng,
        n_control,
        n_treatment,
        distribution=distribution,
        mean=mean,
        sd=sd,
        effect=effect,
        sd_ratio=sd_ratio,
        lognormal_sigma=lognormal_sigma,
    )
    if method in ("welch", "student"):
        r = t_test(d.control, d.treatment, alpha=alpha, equal_variances=method == "student")
    elif method == "mann_whitney":
        r = mann_whitney_test(d.control, d.treatment, alpha=alpha)
    elif method == "bootstrap_bca":
        seed = int(rng.integers(0, 2**31 - 1))
        r = bootstrap_ci(d.control, d.treatment, alpha=alpha, n_resamples=2000, seed=seed)
    else:
        raise ValueError(f"unknown method {method!r}")
    reject = (
        float(r.p_value <= alpha)
        if r.p_value is not None
        else float(1 - _covers(r.confidence_interval, 0.0))
    )
    est = float(d.treatment.mean() - d.control.mean())
    return {
        "reject": reject,
        "covered": _covers(r.confidence_interval, effect),
        "error": est - effect,
    }


def _rep_peeking(
    rng: np.random.Generator, n_per_arm: int, looks: int, p_control: float, alpha: float
) -> dict[str, float]:
    d = binary_two_arm(rng, n_per_arm, n_per_arm, p_control, 0.0)
    cs = np.cumsum(d.control)
    ts = np.cumsum(d.treatment)
    any_reject = 0.0
    final_reject = 0.0
    for k in range(1, looks + 1):
        n = n_per_arm * k // looks
        r = two_proportion_ztest(
            BinaryArm("c", int(cs[n - 1]), n), BinaryArm("t", int(ts[n - 1]), n), alpha=alpha
        )
        rej = float(r.p_value is not None and r.p_value <= alpha)
        any_reject = max(any_reject, rej)
        if k == looks:
            final_reject = rej
    return {"any_look_reject": any_reject, "final_reject": final_reject}


def _rep_clustered_naive(
    rng: np.random.Generator, clusters_per_arm: int, cluster_size: int, icc: float, alpha: float
) -> dict[str, float]:
    d, _, _ = clustered_two_arm(rng, clusters_per_arm, cluster_size, icc=icc)
    r = t_test(d.control, d.treatment, alpha=alpha)
    return {"reject": float(r.p_value is not None and r.p_value <= alpha)}


@dataclass(frozen=True)
class BinaryScenario:
    n_control: int
    n_treatment: int
    p_control: float
    effect: float = 0.0
    alpha: float = 0.05
    ci_method: str = "wald"

    def run(
        self, replications: int, seed: int, n_jobs: int = 1, target_rejection: float | None = None
    ) -> SimulationResult:
        fn = partial(
            _rep_binary,
            n_control=self.n_control,
            n_treatment=self.n_treatment,
            p_control=self.p_control,
            effect=self.effect,
            alpha=self.alpha,
            ci_method=self.ci_method,
        )
        recs = run_monte_carlo(fn, replications, seed, n_jobs)
        if target_rejection is None and self.effect == 0:
            target_rejection = self.alpha
        errors = [r["error"] for r in recs]
        return SimulationResult(
            scenario="binary_two_proportion_ztest",
            replications=replications,
            seed=seed,
            parameters=self.__dict__.copy(),
            estimates=(
                summarize_rate("rejection_rate", [r["reject"] for r in recs], target_rejection),
                summarize_rate("ci_coverage", [r["covered"] for r in recs], 1 - self.alpha),
                summarize_mean("bias", errors, 0.0),
                MonteCarloEstimate(name="rmse", estimate=rmse(errors)),
            ),
        )


@dataclass(frozen=True)
class ContinuousScenario:
    n_control: int
    n_treatment: int
    distribution: Distribution = "normal"
    mean: float = 0.0
    sd: float = 1.0
    effect: float = 0.0
    sd_ratio: float = 1.0
    lognormal_sigma: float = 1.0
    alpha: float = 0.05
    method: str = "welch"

    def run(
        self, replications: int, seed: int, n_jobs: int = 1, target_rejection: float | None = None
    ) -> SimulationResult:
        fn = partial(_rep_continuous, **self.__dict__)
        recs = run_monte_carlo(fn, replications, seed, n_jobs)
        if target_rejection is None and self.effect == 0:
            target_rejection = self.alpha
        errors = [r["error"] for r in recs]
        return SimulationResult(
            scenario=f"continuous_{self.method}",
            replications=replications,
            seed=seed,
            parameters=self.__dict__.copy(),
            estimates=(
                summarize_rate("rejection_rate", [r["reject"] for r in recs], target_rejection),
                summarize_rate("ci_coverage", [r["covered"] for r in recs], 1 - self.alpha),
                summarize_mean("bias", errors, 0.0),
            ),
        )


def peeking_simulation(
    n_per_arm: int,
    looks: int,
    *,
    p_control: float = 0.1,
    alpha: float = 0.05,
    replications: int = 4000,
    seed: int = 0,
    n_jobs: int = 1,
) -> SimulationResult:
    """Type I error when an unadjusted z-test is checked at ``looks`` equally spaced interim
    analyses and the experiment is stopped at the first p ≤ alpha (no true effect)."""
    fn = partial(_rep_peeking, n_per_arm=n_per_arm, looks=looks, p_control=p_control, alpha=alpha)
    recs = run_monte_carlo(fn, replications, seed, n_jobs)
    return SimulationResult(
        scenario="peeking_unadjusted_ztest",
        replications=replications,
        seed=seed,
        parameters={"n_per_arm": n_per_arm, "looks": looks, "p_control": p_control, "alpha": alpha},
        estimates=(
            summarize_rate("type_i_error_any_look", [r["any_look_reject"] for r in recs]),
            summarize_rate("type_i_error_final_only", [r["final_reject"] for r in recs], alpha),
        ),
        notes=(
            "Synthetic data with no true effect. Stopping at the first significant look "
            "inflates the type I error; valid sequential methods arrive in Phase 3.",
        ),
    )


def clustered_naive_simulation(
    clusters_per_arm: int,
    cluster_size: int,
    icc: float,
    *,
    alpha: float = 0.05,
    replications: int = 2000,
    seed: int = 0,
    n_jobs: int = 1,
) -> SimulationResult:
    """Type I error of a unit-level Welch test applied to cluster-randomized data."""
    fn = partial(
        _rep_clustered_naive,
        clusters_per_arm=clusters_per_arm,
        cluster_size=cluster_size,
        icc=icc,
        alpha=alpha,
    )
    recs = run_monte_carlo(fn, replications, seed, n_jobs)
    return SimulationResult(
        scenario="clustered_naive_welch",
        replications=replications,
        seed=seed,
        parameters={
            "clusters_per_arm": clusters_per_arm,
            "cluster_size": cluster_size,
            "icc": icc,
            "alpha": alpha,
        },
        estimates=(summarize_rate("type_i_error", [r["reject"] for r in recs], alpha),),
        notes=("Ignoring clustering understates standard errors when ICC > 0.",),
    )

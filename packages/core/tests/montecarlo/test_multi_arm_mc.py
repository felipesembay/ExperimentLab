"""Predeclared null calibration; docs/statistics/multi-arm.md, seeds301–303."""

import math

import numpy as np
import pytest

from experimentlab.stats import kruskal_wallis, one_way_anova


@pytest.mark.mc
@pytest.mark.parametrize(("scenario", "seed"), [("classical", 301), ("welch", 302), ("rank", 303)])
@pytest.mark.parametrize(
    "replications", [pytest.param(4000, marks=pytest.mark.fast), pytest.param(20000)]
)
def test_multi_arm_null_calibration(scenario, seed, replications, record_property) -> None:
    rng = np.random.default_rng(seed)
    rejected = 0
    for _ in range(replications):
        if scenario == "rank":
            groups = {str(j): rng.exponential(size=100) for j in range(3)}
            result = kruskal_wallis(groups)
        else:
            sizes = (100, 100, 100) if scenario == "classical" else (120, 80, 40)
            scales = (1, 1, 1) if scenario == "classical" else (1, 2, 3)
            groups = {
                str(j): rng.normal(scale=sd, size=n)
                for j, (n, sd) in enumerate(zip(sizes, scales, strict=True))
            }
            result = one_way_anova(groups, equal_variances=scenario == "classical")
        assert result.p_value is not None
        rejected += result.p_value <= 0.05
    rate = rejected / replications
    se = math.sqrt(0.05 * 0.95 / replications)
    for key, value in {
        "scenario": scenario,
        "seed": seed,
        "replications": replications,
        "rejected": rejected,
        "rejection_rate": rate,
        "null_mc_standard_error": se,
        "lower_band": 0.05 - 3 * se,
        "upper_band": 0.05 + 3 * se,
        "classification": "synthetic",
    }.items():
        record_property(key, value)
    assert 0.05 - 3 * se <= rate <= 0.05 + 3 * se

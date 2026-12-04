"""Synthetic quality-first analyses checked against the already validated engine."""

from typing import Any
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest

from experimentlab import stats
from experimentlab.contracts import ExperimentPlan, QualityStatus
from experimentlab_api.datasets.models import ColumnMapping
from experimentlab_api.runs.compute import execute
from experimentlab_api.runs.models import RunRequest
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import prepare

METHODS = [
    "two_proportion_ztest",
    "fisher_exact",
    "chi_square",
    "logistic_regression",
    "welch_t",
    "student_t",
    "mann_whitney_u",
    "bootstrap_ci",
    "permutation_test",
]


def synthetic_inputs(
    method: str = "two_proportion_ztest", *, locked: bool = True, arms: int = 2
) -> tuple[dict[str, Any], pd.DataFrame]:
    binary = method in METHODS[:4]
    plan = ExperimentPlan.model_validate(
        {
            "name": "synthetic plan",
            "hypothesis_null": "No difference",
            "hypothesis_alternative": "A difference",
            "arms": [
                {
                    "key": "control" if i == 0 else f"treatment{i}",
                    "name": str(i),
                    "is_control": i == 0,
                    "allocation": 1 / arms,
                }
                for i in range(arms)
            ],
            "randomization_unit": "user",
            "analysis_unit": "user",
            "primary_metric": {
                "key": "outcome",
                "name": "Synthetic outcome",
                "type": "binary" if binary else "continuous",
                "column": "outcome",
            },
            "mde": {"type": "absolute", "value": 0.02},
            "analysis_method": method,
        }
    )
    mapping = ColumnMapping(
        user_id="id",
        treatment="arm",
        outcomes=("outcome",),
        treatment_labels={str(i): a.key for i, a in enumerate(plan.arms)},
    )
    ids = [uuid4() for _ in range(5)]
    request = RunRequest(
        run_type="frequentist",
        plan_version_id=ids[1],
        dataset_version_id=ids[2],
        mapping_id=ids[3],
        seed=42,
    )
    analyses = prepare(plan, mapping, request, {"id", "arm", "outcome"})
    params = {
        "request": request.model_dump(mode="json"),
        "plan": plan.model_dump(mode="json"),
        "mapping": mapping.model_dump(mode="json"),
        "plan_hash": digest(plan.model_dump(mode="json")),
        "mapping_hash": digest(mapping.model_dump(mode="json")),
        "plan_locked": locked,
        "classification": "synthetic",
        "dataset_sha256": "a" * 64,
        "input_hash": "b" * 64,
        "build": {
            "engine_version": "0.1.0",
            "git_sha": "a" * 40,
            "lock_hash": "b" * 64,
            "source_sha256": "c" * 64,
        },
        "analyses": [a.model_dump(mode="json") for a in analyses],
    }
    rng = np.random.default_rng(2026)
    values = np.concatenate(
        [
            np.r_[np.ones(20 + 10 * i), np.zeros(80 - 10 * i)]
            if binary
            else rng.normal(i * 0.4, 1, 100)
            for i in range(arms)
        ]
    )
    data = pd.DataFrame(
        {"id": np.arange(100 * arms), "arm": np.repeat(np.arange(arms), 100), "outcome": values}
    )
    return {
        "id": ids[0],
        "experiment_id": ids[4],
        "plan_version_id": ids[1],
        "dataset_version_id": ids[2],
        "mapping_id": ids[3],
        "params": params,
    }, data


@pytest.mark.parametrize("method", METHODS)
def test_explicit_method_matches_engine(method: str) -> None:
    run, data = synthetic_inputs(method)
    result = execute(run, data)
    assert result.quality.overall_status == QualityStatus.VALID
    actual = result.comparisons[0].result
    assert actual is not None
    c = data.loc[data.arm == 0, "outcome"].to_numpy()
    t = data.loc[data.arm == 1, "outcome"].to_numpy()
    counts = (stats.BinaryArm("control", 20, 100), stats.BinaryArm("treatment1", 30, 100))
    expected = {
        "two_proportion_ztest": lambda: stats.two_proportion_ztest(
            *counts, ci_method="newcombe", practical_threshold=0.02
        ),
        "fisher_exact": lambda: stats.fisher_exact_test(*counts),
        "chi_square": lambda: stats.chi_square_test(counts),
        "logistic_regression": lambda: stats.logistic_regression(
            data.outcome.to_numpy(), (data.arm == 1).astype(int).to_numpy()
        ),
        "welch_t": lambda: stats.t_test(c, t, practical_threshold=0.02),
        "student_t": lambda: stats.t_test(c, t, equal_variances=True, practical_threshold=0.02),
        "mann_whitney_u": lambda: stats.mann_whitney_test(c, t),
        "bootstrap_ci": lambda: stats.bootstrap_ci(c, t, seed=42, practical_threshold=0.02),
        "permutation_test": lambda: stats.permutation_test(c, t, seed=42),
    }[method]()
    assert (
        actual.p_value == pytest.approx(expected.p_value, rel=1e-10, abs=1e-12)
        if expected.p_value is not None
        else actual.p_value is None
    )
    if actual.confidence_interval:
        assert actual.confidence_interval.lower == pytest.approx(
            expected.confidence_interval.lower, rel=1e-10, abs=1e-12
        )
        assert actual.confidence_interval.upper == pytest.approx(
            expected.confidence_interval.upper, rel=1e-10, abs=1e-12
        )
    assert actual.interpretation is not None
    assert actual.provenance.seed == 42
    assert result.classification == "synthetic"


@pytest.mark.parametrize(
    "issue", ["duplicate_unit", "unknown_arm", "invalid_binary", "missing_id", "infinite"]
)
def test_critical_quality_blocks_confirmation_without_inventing_results(issue: str) -> None:
    run, data = synthetic_inputs()
    if issue == "duplicate_unit":
        data.loc[100:110, "id"] = data.loc[:10, "id"].to_numpy()
    elif issue == "unknown_arm":
        data.loc[:10, "arm"] = 5
    elif issue == "invalid_binary":
        data.loc[0, "outcome"] = 9
    elif issue == "missing_id":
        data.loc[0, "id"] = np.nan
    else:
        data.loc[0, "outcome"] = np.inf
    result = execute(run, data)
    assert result.quality.overall_status == QualityStatus.INVALID
    assert result.confirmatory is False
    assert "quality_invalid" in result.not_confirmatory_reasons
    if issue in {"invalid_binary", "infinite"}:
        assert result.comparisons[0].result is None
        assert result.comparisons[0].error == "invalid_metric_data"


def test_multiple_arms_use_declared_family_and_adjusted_interpretation() -> None:
    run, data = synthetic_inputs(arms=3)
    result = execute(run, data)
    raw = [c.result.p_value for c in result.comparisons]
    expected = stats.adjust_p_values(
        raw, "holm", labels=["outcome:treatment1", "outcome:treatment2"]
    )
    assert result.families["primary"] == expected
    assert result.confirmatory is True
    assert all(
        "adjusted p-value" in c.result.interpretation.statistical for c in result.comparisons
    )
    assert all(c.result.extra["family_size"] == 2 for c in result.comparisons)


def test_omnibus_chi_square_uses_all_arms() -> None:
    run, data = synthetic_inputs("chi_square", arms=3)
    result = execute(run, data)
    assert len(result.comparisons) == 1
    assert result.comparisons[0].treatment == "all_arms"
    assert len(result.comparisons[0].result.arms) == 3


@pytest.mark.parametrize("mode", ["draft", "observational", "method_override", "exploratory"])
def test_exploratory_states_cannot_make_confirmatory_claims(mode: str) -> None:
    run, data = synthetic_inputs()
    if mode == "draft":
        run["params"]["plan_locked"] = False
    elif mode == "observational":
        run["params"]["classification"] = "observational"
    elif mode == "method_override":
        run["params"]["analyses"][0]["method"] = "fisher_exact"
    else:
        run["params"]["request"]["confirmatory_requested"] = False
    result = execute(run, data)
    assert result.confirmatory is False
    assert result.not_confirmatory_reasons
    assert "does not authorize" in result.comparisons[0].result.interpretation.business


def test_seeded_resampling_is_reproducible() -> None:
    run, data = synthetic_inputs("permutation_test")
    first, second = execute(run, data), execute(run, data)
    assert first.comparisons[0].result.p_value == second.comparisons[0].result.p_value
    assert first.comparisons[0].result.statistic == second.comparisons[0].result.statistic

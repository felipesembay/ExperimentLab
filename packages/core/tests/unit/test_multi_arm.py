"""Named independent arms, explicit assumptions and unavailable degenerate tests."""

import json
from functools import partial

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from experimentlab.contracts import AnalysisResult, PracticalSignificance, Severity
from experimentlab.stats import kruskal_wallis, one_way_anova

METHODS = [one_way_anova, partial(one_way_anova, equal_variances=True), kruskal_wallis]
GROUPS = {"control": [1, 2, 3, 4, 5], "B": [2, 3, 4, 7, 10], "C": [0, 2, 3, 8, 11]}


@pytest.mark.parametrize("method", METHODS)
def test_result_contract_and_no_pairwise_claim(method) -> None:
    result = method(GROUPS)
    assert AnalysisResult.model_validate_json(result.model_dump_json()) == result
    assert [a.key for a in result.arms] == list(GROUPS)
    assert result.confidence_interval is result.lift is result.effect_size is None
    assert result.practical_significance == PracticalSignificance.NOT_ASSESSED
    assert result.provenance.params["arm_order"] == list(GROUPS)
    assert len(result.assumptions) >= 3
    assert result.p_value is not None
    assert result.statistic is not None
    json.dumps(result.model_dump(mode="json"), allow_nan=False)


@pytest.mark.parametrize("method", METHODS)
def test_missing_counts_and_samples_are_preserved(method) -> None:
    groups = {k: np.array([*values, np.nan]) for k, values in GROUPS.items()}
    before = {k: v.copy() for k, v in groups.items()}
    result = method(groups)
    assert [a.n for a in result.arms] == [5, 5, 5]
    assert result.provenance.params["excluded_missing"] == dict.fromkeys(GROUPS, 1)
    assert all(d.value == 1 and d.severity == Severity.WARNING for d in result.diagnostics[:3])
    assert result.p_value == method(GROUPS).p_value
    assert any("bias" in w for w in result.warnings)
    for key in groups:
        np.testing.assert_array_equal(groups[key], before[key])


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(
    "groups",
    [
        {},
        {"only": [1, 2]},
        {"": [1, 2], "b": [3, 4]},
        {"   ": [1, 2], "b": [3, 4]},
        {1: [1, 2], "b": [3, 4]},
        {"a": [[1, 2], [3, 4]], "b": [3, 4]},
        {"a": [1, np.inf], "b": [3, 4]},
        {"a": [1, -np.inf], "b": [3, 4]},
        {"a": [1, np.nan], "b": [3, 4]},
        {"a": [], "b": [3, 4]},
        {"a": ["bad", "numbers"], "b": [3, 4]},
        {"a": [1 + 2j, 2 + 1j], "b": [3, 4]},
        [[1, 2], [3, 4]],
    ],
)
def test_rejects_invalid_samples(method, groups) -> None:
    with pytest.raises(ValueError, match=r"groups|arm keys|1-D|infinite|non-missing|convert"):
        method(groups)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("alpha", [0, 1, -0.5, np.nan, np.inf])
def test_invalid_alpha(method, alpha) -> None:
    with pytest.raises(ValueError, match="alpha"):
        method(GROUPS, alpha=alpha)


def test_equal_variance_selection_requires_boolean() -> None:
    with pytest.raises(ValueError, match="boolean"):
        one_way_anova(GROUPS, equal_variances="auto")


@pytest.mark.parametrize("method", METHODS)
def test_all_identical_has_no_fabricated_evidence(method) -> None:
    result = method({"a": [1, 1, 1], "b": [1, 1, 1]})
    assert result.statistic is result.p_value is None
    assert any("unavailable" in w for w in result.warnings)
    json.dumps(result.model_dump(mode="json"), allow_nan=False)


def test_zero_variance_is_not_silent_switch_or_automatic_p_one() -> None:
    groups = {"a": [1, 1, 1], "b": [2, 3, 5]}
    welch = one_way_anova(groups)
    assert welch.method.id == "welch_anova"
    assert welch.p_value is None
    assert one_way_anova(groups, equal_variances=True).p_value is not None
    assert kruskal_wallis(groups).p_value is not None
    assert one_way_anova({"a": [1, 1], "b": [2, 2]}, equal_variances=True).p_value is None


def test_numerical_overflow_is_unavailable_and_json_safe() -> None:
    result = one_way_anova({"a": [1e308, -1e308, 1e308], "b": [1, 2, 3]})
    assert result.p_value is result.statistic is None
    assert any("Non-finite" in w for w in result.warnings)
    json.dumps(result.model_dump(mode="json"), allow_nan=False)


def test_rank_small_sample_and_estimand_warning() -> None:
    result = kruskal_wallis({"a": [1, 2, 3], "b": [4, 5, 6]})
    assert any("n < 5" in w for w in result.warnings)
    assert any("not a test of means" in limitation for limitation in result.limitations)
    assert "means" not in result.hypotheses.null


@given(shift=st.floats(-100, 100), scale=st.floats(0.1, 10))
def test_translation_and_positive_scale_invariance(shift: float, scale: float) -> None:
    transformed = {k: np.array(v) * scale + shift for k, v in GROUPS.items()}
    for method in METHODS:
        before, after = method(GROUPS), method(transformed)
        assert after.p_value == pytest.approx(before.p_value, rel=1e-10, abs=1e-12)


def test_arm_order_does_not_change_omnibus_evidence() -> None:
    for method in METHODS:
        first = method(GROUPS)
        reverse = method(dict(reversed(list(GROUPS.items()))))
        assert reverse.p_value == pytest.approx(first.p_value, rel=1e-10, abs=1e-12)
        assert [a.key for a in reverse.arms] == list(reversed(GROUPS))

import json
import math

import pytest
from pydantic import ValidationError

from experimentlab import contracts as c


def _result(**overrides: object) -> c.AnalysisResult:
    base: dict[str, object] = {
        "method": c.MethodInfo(id="m", name="M"),
        "estimand": "difference in proportions (T - C)",
        "hypotheses": c.Hypotheses(
            null="d = 0", alternative="d != 0", sidedness=c.Sidedness.TWO_SIDED
        ),
        "arms": (c.ArmSummary(key="control", n=10), c.ArmSummary(key="treatment", n=10)),
        "provenance": c.Provenance(engine_version="test"),
    }
    base.update(overrides)
    return c.AnalysisResult(**base)  # type: ignore[arg-type]


def test_analysis_result_roundtrip_json() -> None:
    r = _result(
        p_value=0.03,
        confidence_interval=c.ConfidenceInterval(level=0.95, lower=-0.1, upper=0.2, method="wald"),
    )
    again = c.AnalysisResult.model_validate_json(r.model_dump_json())
    assert again == r
    assert again.schema_version == c.SCHEMA_VERSION


def test_results_are_frozen() -> None:
    r = _result()
    with pytest.raises(ValidationError):
        r.p_value = 0.5  # type: ignore[misc]


def test_unknown_fields_rejected() -> None:
    with pytest.raises(ValidationError):
        _result(observed_power=0.9)


def test_p_value_bounds() -> None:
    with pytest.raises(ValidationError):
        _result(p_value=1.5)


def test_ci_order_validated() -> None:
    with pytest.raises(ValidationError):
        c.ConfidenceInterval(level=0.95, lower=1.0, upper=0.0, method="x")


def test_nan_serialized_as_null() -> None:
    r = _result(effect_size=c.EffectSize(name="d", value=math.nan))
    payload = json.loads(r.model_dump_json())
    assert payload["effect_size"]["value"] is None


def _metric(**kw: object) -> c.MetricSpec:
    base: dict[str, object] = {
        "key": "conv",
        "name": "Conversion",
        "type": c.MetricType.BINARY,
        "column": "converted",
    }
    base.update(kw)
    return c.MetricSpec(**base)  # type: ignore[arg-type]


def _plan(**kw: object) -> c.ExperimentPlan:
    base: dict[str, object] = {
        "name": "exp",
        "hypothesis_null": "no difference",
        "hypothesis_alternative": "difference",
        "arms": (
            c.Arm(key="c", name="Control", is_control=True, allocation=0.5),
            c.Arm(key="t", name="Treatment", allocation=0.5),
        ),
        "randomization_unit": "user",
        "analysis_unit": "user",
        "primary_metric": _metric(),
        "mde": c.MDE(type=c.MDEType.RELATIVE, value=0.05),
        "analysis_method": "two_proportion_ztest",
    }
    base.update(kw)
    return c.ExperimentPlan(**base)  # type: ignore[arg-type]


def test_plan_valid() -> None:
    assert _plan().alpha == 0.05


def test_plan_requires_single_control() -> None:
    with pytest.raises(ValidationError, match="control"):
        _plan(
            arms=(
                c.Arm(key="a", name="A", allocation=0.5),
                c.Arm(key="b", name="B", allocation=0.5),
            )
        )


def test_plan_allocation_sums_to_one() -> None:
    with pytest.raises(ValidationError, match="sum to 1"):
        _plan(
            arms=(
                c.Arm(key="c", name="C", is_control=True, allocation=0.5),
                c.Arm(key="t", name="T", allocation=0.4),
            )
        )


def test_ratio_metric_needs_numerator_denominator() -> None:
    with pytest.raises(ValidationError):
        _metric(type=c.MetricType.RATIO, column=None)
    m = _metric(type=c.MetricType.RATIO, column=None, numerator="rev", denominator="sessions")
    assert m.numerator == "rev"


def test_guardrails_flagged() -> None:
    with pytest.raises(ValidationError, match="guardrail"):
        _plan(guardrail_metrics=(_metric(key="g"),))


def test_json_schemas_generate() -> None:
    for model in (
        c.AnalysisResult,
        c.ExperimentPlan,
        c.PowerResult,
        c.QualityReport,
        c.SimulationResult,
    ):
        schema = model.model_json_schema()
        assert schema["type"] == "object"


def test_multiple_comparison_lengths_validated() -> None:
    with pytest.raises(ValidationError, match="align"):
        c.MultipleComparisonResult(
            method="holm",
            alpha=0.05,
            error_rate="FWER",
            labels=("a",),
            p_values=(0.1, 0.2),
            adjusted_p_values=(0.1,),
            reject=(False,),
        )


def test_plan_duplicate_arm_keys() -> None:
    with pytest.raises(ValidationError, match="unique"):
        _plan(
            arms=(
                c.Arm(key="c", name="C", is_control=True, allocation=0.5),
                c.Arm(key="c", name="T", allocation=0.5),
            )
        )

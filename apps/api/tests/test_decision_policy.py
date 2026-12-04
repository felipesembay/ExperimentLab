"""Artificial interval fixtures test business boundaries, not statistical calibration."""

import copy

import pytest
from test_analysis_compute import synthetic_inputs

from experimentlab.contracts import ConfidenceInterval, MetricSpec
from experimentlab_api.experiments.policy import recommend
from experimentlab_api.runs.compute import execute
from experimentlab_api.runs.models import Comparison


def evidence(lower: float = 0.1, upper: float = 0.3, p: float = 0.001) -> tuple:
    run, data = synthetic_inputs()
    execution = execute(run, data)
    run.update(status="succeeded", confirmatory=True, run_type="frequentist")
    result = execution.comparisons[0].result
    result = result.model_copy(
        update={
            "confidence_interval": ConfidenceInterval(
                level=0.95, lower=lower, upper=upper, method="synthetic_interval"
            ),
            "extra": {**result.extra, "adjusted_p_value": p},
            "p_value": p,
        }
    )
    execution = execution.model_copy(
        update={
            "comparisons": (execution.comparisons[0].model_copy(update={"result": result}),),
            "confirmatory": True,
            "not_confirmatory_reasons": (),
        }
    )
    return run, execution


@pytest.mark.parametrize(
    ("lower", "upper", "p", "choice"),
    [
        (0.1, 0.3, 0.001, "ship"),
        (-0.3, -0.1, 0.001, "do_not_ship"),
        (-0.01, 0.015, 0.4, "do_not_ship"),
        (-0.1, 0.3, 0.4, "inconclusive"),
        (0.001, 0.1, 0.01, "iterate"),
        (0.02, 0.1, 0.01, "ship"),
    ],
)
def test_primary_boundaries(lower: float, upper: float, p: float, choice: str) -> None:
    run, output = evidence(lower, upper, p)
    assert recommend(run, output).recommendation == choice


@pytest.mark.parametrize(
    ("lower", "upper", "p", "choice"),
    [(-0.2, -0.1, 0.001, "do_not_ship"), (-0.1, 0.1, 0.6, "iterate"), (-0.05, 0.1, 0.6, "ship")],
)
def test_guardrail_harm_uncertainty_and_clearance(
    lower: float, upper: float, p: float, choice: str
) -> None:
    run, output = evidence()
    guard = MetricSpec(
        key="retention",
        name="Synthetic guardrail",
        type="binary",
        column="retention",
        is_guardrail=True,
        tolerance=0.05,
    )
    run["params"]["plan"]["guardrail_metrics"] = [guard.model_dump(mode="json")]
    result = output.comparisons[0].result.model_copy(
        update={
            "confidence_interval": ConfidenceInterval(
                level=0.95, lower=lower, upper=upper, method="synthetic_interval"
            ),
            "extra": {"adjusted_p_value": p},
        }
    )
    output = output.model_copy(
        update={
            "comparisons": (
                *output.comparisons,
                Comparison(
                    metric_key="retention", role="guardrail", treatment="treatment1", result=result
                ),
            )
        }
    )
    assert recommend(run, output).recommendation == choice


def test_direction_and_relative_mde_are_historical() -> None:
    run, output = evidence(-0.3, -0.1)
    run["params"]["plan"]["primary_metric"]["direction"] = "decrease"
    run["params"]["plan"]["mde"] = {"type": "relative", "value": 0.1}
    run["params"]["plan"]["baseline"] = 0.5
    result = recommend(run, output)
    assert result.recommendation == "ship"
    assert result.evidence["primary"]["mde"] == 0.05


@pytest.mark.parametrize(
    "mode",
    [
        "not_confirmatory",
        "observational",
        "superseded",
        "archived",
        "unsupported",
        "missing_guard",
        "low_confidence",
        "multiarm",
    ],
)
def test_missing_or_inapplicable_evidence_never_ships(mode: str) -> None:
    run, output = evidence()
    kwargs = {}
    if mode == "not_confirmatory":
        run["confirmatory"] = False
    elif mode == "observational":
        output = output.model_copy(update={"classification": "observational"})
    elif mode in {"superseded", "archived"}:
        kwargs[mode] = True
    elif mode == "unsupported":
        c = output.comparisons[0]
        output = output.model_copy(
            update={
                "comparisons": (
                    c.model_copy(
                        update={
                            "result": c.result.model_copy(
                                update={
                                    "method": c.result.method.model_copy(
                                        update={"id": "fisher_exact"}
                                    )
                                }
                            )
                        }
                    ),
                )
            }
        )
    elif mode == "missing_guard":
        run["params"]["plan"]["guardrail_metrics"] = [
            {
                "key": "g",
                "name": "synthetic guard",
                "column": "g",
                "type": "binary",
                "is_guardrail": True,
                "tolerance": 0.1,
            }
        ]
    elif mode == "low_confidence":
        c = output.comparisons[0]
        ci = c.result.confidence_interval.model_copy(update={"level": 0.5})
        output = output.model_copy(
            update={
                "comparisons": (
                    c.model_copy(
                        update={"result": c.result.model_copy(update={"confidence_interval": ci})}
                    ),
                )
            }
        )
    else:
        arms = copy.deepcopy(run["params"]["plan"]["arms"])
        arms.append({**arms[1], "key": "treatment2"})
        for a in arms:
            a["allocation"] = 1 / 3
        run["params"]["plan"]["arms"] = arms
    assert recommend(run, output, **kwargs).recommendation == "inconclusive"

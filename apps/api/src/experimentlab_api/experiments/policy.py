"""Deterministic decision-rules.md v1 over existing pointwise engine intervals."""

import math
from typing import Any

from experimentlab.contracts import Direction, ExperimentPlan, MetricSpec, QualityStatus
from experimentlab_api.experiments.models import Recommendation
from experimentlab_api.runs.models import Comparison, Execution

SUPPORTED = {"two_proportion_ztest", "welch_t", "student_t"}


def benefit(comparison: Comparison, metric: MetricSpec) -> dict[str, Any] | None:
    result = comparison.result
    if (
        result is None
        or result.method.id not in SUPPORTED
        or result.confidence_interval is None
        or result.lift is None
    ):
        return None
    lower, upper = result.confidence_interval.lower, result.confidence_interval.upper
    point = result.lift.absolute.estimate
    if metric.direction == Direction.DECREASE:
        lower, upper, point = (
            -upper if upper is not None else None,
            -lower if lower is not None else None,
            -point if point is not None else None,
        )
    adjusted = result.extra.get("adjusted_p_value")
    if point is None or adjusted is None or not isinstance(adjusted, int | float):
        return None
    if any(
        value is not None and not math.isfinite(value) for value in (lower, upper, point, adjusted)
    ):
        return None
    return {
        "metric_key": metric.key,
        "treatment": comparison.treatment,
        "lower": lower,
        "upper": upper,
        "estimate": point,
        "raw_p_value": result.p_value,
        "adjusted_p_value": adjusted,
        "direction": metric.direction.value,
        "confidence_level": result.confidence_interval.level,
    }


def recommend(
    run: dict[str, Any], execution: Execution, *, superseded: bool = False, archived: bool = False
) -> Recommendation:
    plan = ExperimentPlan.model_validate(run["params"]["plan"])
    evidence: dict[str, Any] = {}

    def output(choice: str, *reasons: str) -> Recommendation:
        return Recommendation.model_validate(
            {
                "run_id": run["id"],
                "plan_version_id": run["plan_version_id"],
                "classification": execution.classification,
                "input_hash": execution.provenance["input_hash"],
                "recommendation": choice,
                "reasons": reasons,
                "evidence": evidence,
            }
        )

    if execution.quality.overall_status == QualityStatus.INVALID:
        return output("invalid_experiment", "critical_quality")
    if (
        run["status"] != "succeeded"
        or run["run_type"] != "frequentist"
        or not run["confirmatory"]
        or not execution.confirmatory
        or execution.not_confirmatory_reasons
        or execution.classification == "observational"
        or execution.quality.overall_status != QualityStatus.VALID
    ):
        return output("inconclusive", "not_confirmatory")
    if superseded or archived:
        return output("inconclusive", "plan_superseded" if superseded else "experiment_archived")
    primary = [c for c in execution.comparisons if c.role == "primary"]
    if len(plan.arms) != 2 or len(primary) != 1:
        return output("inconclusive", "simultaneous_practical_intervals_unavailable")
    value = benefit(primary[0], plan.primary_metric)
    if value is None:
        return output("inconclusive", "unsupported_primary_estimand")
    if value["confidence_level"] + 1e-12 < 1 - plan.alpha:
        return output("inconclusive", "inadequate_interval_level")
    mde = plan.mde.value
    if plan.mde.type.value == "relative":
        if plan.baseline is None or not math.isfinite(plan.baseline) or plan.baseline <= 0:
            return output("inconclusive", "historical_baseline_missing")
        mde *= plan.baseline
    if not math.isfinite(mde) or mde <= 0:
        return output("inconclusive", "invalid_mde_scale")
    evidence["primary"] = {**value, "mde": mde, "alpha": plan.alpha}
    evidence["guardrails"] = []
    uncertain = False
    for metric in plan.guardrail_metrics:
        matches = [
            c
            for c in execution.comparisons
            if c.role == "guardrail"
            and c.metric_key == metric.key
            and c.treatment == primary[0].treatment
        ]
        if len(matches) != 1 or metric.tolerance is None or metric.tolerance < 0:
            return output("inconclusive", "guardrail_evidence_missing")
        guard = benefit(matches[0], metric)
        if guard is None or guard["confidence_level"] + 1e-12 < 1 - plan.alpha:
            return output("inconclusive", "unsupported_guardrail_estimand")
        evidence["guardrails"].append({**guard, "tolerance": metric.tolerance})
        if (
            guard["upper"] is not None
            and guard["upper"] < -metric.tolerance
            and guard["adjusted_p_value"] <= plan.alpha
        ):
            return output("do_not_ship", "guardrail_harm_beyond_tolerance")
        if guard["lower"] is None or guard["lower"] < -metric.tolerance:
            uncertain = True
    if (
        value["upper"] is not None
        and value["upper"] < 0
        and value["adjusted_p_value"] <= plan.alpha
    ):
        return output("do_not_ship", "primary_harm")
    if value["upper"] is not None and value["upper"] < mde:
        return output("do_not_ship", "effect_smaller_than_mde_supported")
    if value["adjusted_p_value"] > plan.alpha:
        return output("inconclusive", "primary_not_significant")
    if uncertain:
        return output("iterate", "guardrail_safety_uncertain")
    if value["lower"] is not None and value["lower"] >= mde:
        return output("ship")
    return output("iterate", "practical_benefit_uncertain")

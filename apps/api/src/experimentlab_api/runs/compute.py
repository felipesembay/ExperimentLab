"""Quality-first engine orchestration; explicit methods, no automatic selection."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import numpy as np
import pandas as pd

from experimentlab import stats
from experimentlab.contracts import (
    AnalysisResult,
    CheckResult,
    CheckStatus,
    ExperimentPlan,
    MetricSpec,
    MultipleComparisonResult,
    PracticalSignificance,
    QualityReport,
    QualityStatus,
    Severity,
)
from experimentlab.interpretation import interpret
from experimentlab.quality import run_quality_checks
from experimentlab.quality.config import OutcomeSpec, QualityConfig
from experimentlab.quality.report import overall_status
from experimentlab_api.datasets.models import ColumnMapping
from experimentlab_api.runs.models import Comparison, Execution, MetricAnalysis, RunRequest
from experimentlab_api.runs.service import metric_specs


def normalize_label(value: Any) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, bool | np.bool_):
        return "true" if value else "false"
    if isinstance(value, float | np.floating) and np.isfinite(value) and value == int(value):
        return str(int(value))
    return str(value)


def quality(
    df: pd.DataFrame, plan: ExperimentPlan, mapping: ColumnMapping, request: RunRequest
) -> tuple[pd.DataFrame, QualityReport]:
    data = df.copy(deep=False)
    marker = "__unmapped__"
    while marker in {a.key for a in plan.arms}:
        marker = "_" + marker
    data[mapping.treatment] = df[mapping.treatment].map(
        lambda value: (
            None
            if normalize_label(value) is None
            else mapping.treatment_labels.get(normalize_label(value) or "", marker)
        )
    )
    metrics = metric_specs(plan)
    window = None
    if plan.start_date is not None and plan.planned_duration_days is not None:
        start = datetime.combine(plan.start_date, datetime.min.time(), tzinfo=UTC)
        window = (start, start + timedelta(days=plan.planned_duration_days))
    config = QualityConfig(
        treatment=mapping.treatment,
        arms=tuple(a.key for a in plan.arms),
        control=next(a.key for a in plan.arms if a.is_control),
        user_id=mapping.user_id,
        outcomes=tuple(
            OutcomeSpec(m.column, m.type, non_negative=m.column == mapping.revenue)
            for m, _ in metrics.values()
        ),
        expected_allocation={a.key: a.allocation for a in plan.arms},
        covariates=request.pre_treatment_covariates,
        timestamp=mapping.timestamp,
        window=window,
        randomization_unit=plan.randomization_unit,
        analysis_unit=plan.analysis_unit,
        cluster_id=mapping.cluster_id,
    )
    for name in request.pre_treatment_covariates:
        if not pd.api.types.is_numeric_dtype(data[name]) and data[name].nunique() > 32:
            raise ValueError("Categorical covariate exceeds the bounded design budget")
    report = run_quality_checks(data, config)
    infinite = {
        m.column: int(
            np.isinf(pd.to_numeric(data[m.column], errors="coerce").to_numpy(dtype=float)).sum()
        )
        for m, _ in metrics.values()
    }
    if any(infinite.values()):
        checks = (
            *report.checks,
            CheckResult(
                id="INPUT-01",
                name="Finite numeric outcomes",
                status=CheckStatus.FAIL,
                severity=Severity.CRITICAL,
                message="Infinite numeric outcomes are not analyzable.",
                evidence={"infinite_counts": infinite},
                reference="docs/architecture/analysis-runs.md",
            ),
        )
        report = QualityReport(
            overall_status=overall_status(checks),
            checks=checks,
            blocks_confirmatory=True,
            summary="Critical nonfinite outcomes block confirmatory conclusions.",
        )
    return data, report


def reasons(
    params: dict[str, Any],
    request: RunRequest,
    plan: ExperimentPlan,
    report: QualityReport,
    comparisons: tuple[Comparison, ...],
) -> list[str]:
    output = []
    if request.run_type != "frequentist":
        output.append("quality_only")
    if not request.confirmatory_requested:
        output.append("exploratory_requested")
    if not params["plan_locked"]:
        output.append("plan_not_preregistered")
    if params["classification"] == "observational":
        output.append("observational_data")
    if report.overall_status != QualityStatus.VALID:
        output.append("quality_" + report.overall_status.value)
    if request.alpha not in (None, plan.alpha):
        output.append("alpha_differs_from_plan")
    if {a["metric_key"] for a in params["analyses"]} != set(metric_specs(plan)):
        output.append("metric_family_differs_from_plan")
    if any(a["method"] != plan.analysis_method for a in params["analyses"]):
        output.append("method_differs_from_plan")
    if any(
        a["ci_method"] != "newcombe" or a["bootstrap_method"] != "BCa" or a["n_resamples"] != 10000
        for a in params["analyses"]
    ):
        output.append("parameters_not_prespecified")
    if request.pre_treatment_covariates:
        output.append("covariates_not_prespecified_in_plan")
    if params["mapping"].get("cluster_id") or plan.randomization_unit != plan.analysis_unit:
        output.append("clustered_inference_unsupported")
    if any(c.result is None for c in comparisons):
        output.append("analysis_not_estimable")
    if any(
        c.result is not None
        and any(
            w != "Intervals are pointwise; adjusted p-values apply to the declared family."
            for w in c.result.warnings
        )
        for c in comparisons
    ):
        output.append("method_regime_warning")
    if (
        any(c.result is not None and c.result.p_value is None for c in comparisons)
        and len(plan.arms) > 2
    ):
        output.append("simultaneous_interval_not_available")
    return output


def apply_method(
    data: pd.DataFrame,
    plan: ExperimentPlan,
    mapping: ColumnMapping,
    request: RunRequest,
    analysis: MetricAnalysis,
    metric: MetricSpec,
    treatment: str,
) -> tuple[AnalysisResult, int]:
    column = metric.column
    assert column is not None
    control = next(a.key for a in plan.arms if a.is_control)
    labels = (
        tuple(a.key for a in plan.arms) if analysis.method == "chi_square" else (control, treatment)
    )
    pair = data[data[mapping.treatment].isin(labels)]
    numeric = pd.to_numeric(pair[column], errors="coerce")
    if (numeric.isna() & pair[column].notna()).any() or np.isinf(
        numeric.to_numpy(dtype=float)
    ).any():
        raise ValueError("Invalid numeric data")
    c = numeric[pair[mapping.treatment] == control].to_numpy(dtype=float)
    t = numeric[pair[mapping.treatment] == treatment].to_numpy(dtype=float)
    alpha = request.alpha if request.alpha is not None else plan.alpha
    threshold = None
    if metric.key == plan.primary_metric.key:
        threshold = (
            plan.mde.value
            if plan.mde.type.value == "absolute"
            else (
                plan.mde.value * plan.baseline
                if plan.baseline is not None and plan.baseline > 0
                else None
            )
        )
    elif metric.is_guardrail:
        threshold = metric.tolerance
    missing = int(numeric.isna().sum())
    if analysis.method in {"two_proportion_ztest", "fisher_exact", "chi_square"}:
        arms = stats.binary_counts(
            numeric.to_numpy(dtype=float), pair[mapping.treatment].to_numpy(), control, treatment
        )
        if analysis.method == "two_proportion_ztest":
            return stats.two_proportion_ztest(
                *arms,
                alpha=alpha,
                sidedness=plan.sidedness,
                ci_method=analysis.ci_method,
                practical_threshold=threshold,
            ), missing
        if analysis.method == "fisher_exact":
            return stats.fisher_exact_test(*arms, alpha=alpha, sidedness=plan.sidedness), missing
        all_arms = tuple(
            stats.BinaryArm(
                key=arm.key,
                successes=int(
                    numeric[(pair[mapping.treatment] == arm.key) & numeric.notna()].sum()
                ),
                n=int(((pair[mapping.treatment] == arm.key) & numeric.notna()).sum()),
            )
            for arm in plan.arms
        )
        return stats.chi_square_test(all_arms), missing
    if analysis.method == "logistic_regression":
        complete = numeric.notna()
        cov = (
            pair.loc[complete, list(request.pre_treatment_covariates)]
            if request.pre_treatment_covariates
            else None
        )
        if cov is not None:
            if (
                cov.isna().any().any()
                or len(cov) > 20000
                or any(
                    cov[k].nunique() > 32 for k in cov if not pd.api.types.is_numeric_dtype(cov[k])
                )
            ):
                raise ValueError("Logistic design exceeds bounded support")
            if pd.get_dummies(cov, drop_first=True).shape[1] > 64:
                raise ValueError("Logistic design too wide")
        return stats.logistic_regression(
            numeric[complete].to_numpy(),
            (pair.loc[complete, mapping.treatment] == treatment).astype(int).to_numpy(),
            cov,
            alpha=alpha,
            sidedness=plan.sidedness,
            control_key=control,
            treatment_key=treatment,
        ), missing
    if analysis.method in {"welch_t", "student_t"}:
        return stats.t_test(
            c,
            t,
            alpha=alpha,
            sidedness=plan.sidedness,
            equal_variances=analysis.method == "student_t",
            practical_threshold=threshold,
            control_key=control,
            treatment_key=treatment,
        ), missing
    if analysis.method == "mann_whitney_u":
        return stats.mann_whitney_test(
            c,
            t,
            alpha=alpha,
            sidedness=plan.sidedness,
            control_key=control,
            treatment_key=treatment,
        ), missing
    if analysis.n_resamples * (len(c) + len(t)) > 20000000:
        raise ValueError("Resampling work budget exceeded")
    if analysis.method == "bootstrap_ci":
        return stats.bootstrap_ci(
            c,
            t,
            method=analysis.bootstrap_method,
            n_resamples=analysis.n_resamples,
            alpha=alpha,
            seed=request.seed,
            practical_threshold=threshold,
        ), missing
    return stats.permutation_test(
        c, t, n_resamples=analysis.n_resamples, sidedness=plan.sidedness, seed=request.seed
    ), missing


def adjust_families(
    comparisons: Sequence[Comparison], plan: ExperimentPlan, alpha: float
) -> dict[str, MultipleComparisonResult]:
    families: dict[str, MultipleComparisonResult] = {}
    for role in ("primary", "secondary", "guardrail"):
        included = [(i, c) for i, c in enumerate(comparisons) if c.role == role]
        if included and all(
            c.result is not None and c.result.p_value is not None for _, c in included
        ):
            correction_result = stats.adjust_p_values(
                [cast(float, cast(AnalysisResult, c.result).p_value) for _, c in included],
                plan.multiple_comparison_strategy,
                alpha=alpha,
                labels=[f"{c.metric_key}:{c.treatment}" for _, c in included],
            )
            families[role] = correction_result
    return families


def execute(run: dict[str, Any], df: pd.DataFrame) -> Execution:
    params = run["params"]
    request = RunRequest.model_validate(params["request"])
    plan = ExperimentPlan.model_validate(params["plan"])
    mapping = ColumnMapping.model_validate(params["mapping"])
    data, report = quality(df, plan, mapping, request)
    metrics = metric_specs(plan)
    comparisons = []
    if request.run_type == "frequentist":
        for raw in params["analyses"]:
            analysis = MetricAnalysis.model_validate(raw)
            metric, role = metrics[analysis.metric_key]
            for arm in plan.arms:
                if arm.is_control:
                    continue
                if analysis.method == "chi_square" and arm.key != next(
                    a.key for a in plan.arms if not a.is_control
                ):
                    continue
                try:
                    computed_result, missing = apply_method(
                        data, plan, mapping, request, analysis, metric, arm.key
                    )
                    computed_result = AnalysisResult.model_validate_json(
                        computed_result.model_dump_json()
                    )  # JSON cannot contain NaN/Inf.
                    comparisons.append(
                        Comparison(
                            metric_key=metric.key,
                            role=role,
                            treatment="all_arms" if analysis.method == "chi_square" else arm.key,
                            result=computed_result,
                            missing_outcomes_excluded=missing,
                        )
                    )
                except (ValueError, ArithmeticError, np.linalg.LinAlgError):
                    comparisons.append(
                        Comparison(
                            metric_key=metric.key,
                            role=role,
                            treatment="all_arms" if analysis.method == "chi_square" else arm.key,
                            result=None,
                            error="invalid_metric_data",
                        )
                    )
    families = adjust_families(comparisons, plan, request.alpha or plan.alpha)
    blocked = reasons(params, request, plan, report, tuple(comparisons))
    if request.run_type == "frequentist" and not comparisons:
        blocked.append("no_comparisons")
    if plan.mde.type.value == "relative" and (plan.baseline is None or plan.baseline <= 0):
        blocked.append("historical_baseline_missing_for_relative_mde")
    decorated = []
    counters = dict.fromkeys(families, 0)
    provenance = {
        "run_id": str(run["id"]),
        "experiment_id": str(run["experiment_id"]),
        "plan_version_id": str(run["plan_version_id"]),
        "dataset_version_id": str(run["dataset_version_id"]),
        "mapping_id": str(run["mapping_id"]),
        "dataset_sha256": params["dataset_sha256"],
        "plan_hash": params["plan_hash"],
        "mapping_hash": params["mapping_hash"],
        "input_hash": params["input_hash"],
        "classification": params["classification"],
        "seed": request.seed,
        **params["build"],
        "input_rows": len(df),
    }
    for comparison in comparisons:
        result: AnalysisResult | None = comparison.result
        if result is not None:
            extra = dict(result.extra)
            family = families.get(comparison.role)
            adjusted = result.p_value
            if family:
                index = counters[comparison.role]
                counters[comparison.role] += 1
                adjusted = family.adjusted_p_values[index]
                extra.update(
                    adjusted_p_value=adjusted,
                    multiplicity_method=family.method,
                    error_rate=family.error_rate,
                    family_size=len(family.labels),
                )
            result = result.model_copy(
                update={
                    "extra": extra,
                    "provenance": result.provenance.model_copy(
                        update={
                            "seed": request.seed,
                            "params": {**result.provenance.params, **provenance},
                        }
                    ),
                }
            )
            display = result
            if family and len(family.labels) > 1:
                display = result.model_copy(
                    update={"practical_significance": PracticalSignificance.NOT_ASSESSED}
                )
                result = result.model_copy(
                    update={
                        "practical_significance": PracticalSignificance.NOT_ASSESSED,
                        "warnings": (
                            *result.warnings,
                            "Intervals are pointwise; adjusted p-values "
                            "apply to the declared family.",
                        ),
                    }
                )
            display = interpret(
                display,
                quality=report,
                exploratory=bool(blocked),
                locale=request.locale,
                alpha=request.alpha or plan.alpha,
                direction=metrics[comparison.metric_key][0].direction,
                multiplicity=family if family is not None and len(family.labels) > 1 else None,
                comparison_index=index if family is not None and len(family.labels) > 1 else None,
            )
            interpretation = display.interpretation
            if (
                interpretation is not None
                and blocked
                and report.overall_status != QualityStatus.INVALID
            ):
                business = (
                    "Análise exploratória ou com limitações: "
                    "esta execução não autoriza recomendação de implantação."
                    if request.locale == "pt-BR"
                    else "Exploratory or limited analysis: this run does not authorize rollout."
                )
                interpretation = interpretation.model_copy(update={"business": business})
            if params["classification"] == "observational":
                result = result.model_copy(
                    update={
                        "limitations": (
                            *result.limitations,
                            "Observational associations do not identify a causal treatment effect.",
                        )
                    }
                )
            result = result.model_copy(update={"interpretation": interpretation})
            comparison = comparison.model_copy(update={"result": result})
        decorated.append(comparison)
    warnings = (
        ("Synthetic data; outputs do not describe a real experiment.",)
        if params["classification"] == "synthetic"
        else ()
    )
    if params["classification"] == "observational":
        warnings = ("Observational data: associations do not establish a causal treatment effect.",)
    return Execution(
        run_id=run["id"],
        run_type=request.run_type,
        classification=params["classification"],
        quality=report,
        comparisons=tuple(decorated),
        families=families,
        confirmatory=not blocked,
        not_confirmatory_reasons=tuple(blocked),
        provenance=provenance,
        warnings=warnings,
    )

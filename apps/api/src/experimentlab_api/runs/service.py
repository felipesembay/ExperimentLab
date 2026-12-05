"""Validate/freeze inputs, enqueue atomically, and expose owner-scoped run polling."""

from typing import Any
from uuid import UUID

from sqlalchemy.engine import Engine

from experimentlab.contracts import ExperimentPlan, MetricType, Sidedness
from experimentlab_api.datasets.models import ColumnMapping
from experimentlab_api.jobs import PostgresJobQueue
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.runs.models import MetricAnalysis, RunRequest, RunView
from experimentlab_api.runs.provenance import digest, runtime


class RunError(Exception):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__("Run request could not be completed")


def metric_specs(plan: ExperimentPlan) -> dict[str, tuple[Any, str]]:
    entries = [
        (plan.primary_metric, "primary"),
        *((m, "secondary") for m in plan.secondary_metrics),
        *((m, "guardrail") for m in plan.guardrail_metrics),
    ]
    if len({m.key for m, _ in entries}) != len(entries) or len(entries) > 16:
        raise ValueError("Ambiguous or oversized metric family")
    return {m.key: (m, role) for m, role in entries}


def prepare(
    plan: ExperimentPlan, mapping: ColumnMapping, request: RunRequest, columns: set[str]
) -> tuple[MetricAnalysis, ...]:
    metrics = metric_specs(plan)
    if len(plan.arms) > 8 or plan.multiple_comparison_strategy not in {"holm", "bonferroni", "bh"}:
        raise ValueError("Unsupported declared family")
    if not mapping.columns() <= columns or set(mapping.treatment_labels.values()) != {
        a.key for a in plan.arms
    }:
        raise ValueError("Mapping and declared plan disagree")
    if not set(request.pre_treatment_covariates) <= set(mapping.covariates) | set(
        mapping.pre_experiment_metrics
    ):
        raise ValueError("Covariates need an explicit mapped pre-treatment declaration")
    for metric, _ in metrics.values():
        if metric.type == MetricType.RATIO or metric.column not in mapping.outcomes:
            raise ValueError("MVP requires a directly mapped outcome column")
    if request.run_type == "quality":
        return ()
    analyses = request.analyses or tuple(
        MetricAnalysis(metric_key=key, method=plan.analysis_method) for key in metrics
    )
    for analysis in analyses:
        if analysis.metric_key not in metrics:
            raise ValueError("Unknown metric")
        metric = metrics[analysis.metric_key][0]
        binary = analysis.method in {
            "two_proportion_ztest",
            "fisher_exact",
            "chi_square",
            "logistic_regression",
        }
        if binary != (metric.type == MetricType.BINARY):
            raise ValueError("Explicit method and metric type disagree")
        if (
            analysis.method in {"bootstrap_ci", "chi_square"}
            and plan.sidedness != Sidedness.TWO_SIDED
        ):
            raise ValueError("This engine method is two-sided only")
        if (
            analysis.method == "logistic_regression"
            and len(plan.arms) > 2
            and request.pre_treatment_covariates
        ):
            raise ValueError(
                "Adjusted multi-arm logistic models need a separately declared estimand"
            )
        if (plan.sidedness == Sidedness.GREATER and metric.direction.value != "increase") or (
            plan.sidedness == Sidedness.LESS and metric.direction.value != "decrease"
        ):
            raise ValueError("One-sided plan direction disagrees")
    return analyses


class RunService:
    def __init__(self, engine: Engine, git_sha: str | None) -> None:
        self.engine = engine
        self.git_sha = git_sha

    def enqueue(self, actor: Actor, experiment_id: UUID, request: RunRequest) -> RunView:
        return self._enqueue(actor, experiment_id, request)

    def rerun(self, actor: Actor, source_id: UUID) -> RunView:
        return self._enqueue(actor, None, None, source_id)

    def _enqueue(
        self,
        actor: Actor,
        experiment_id: UUID | None,
        request: RunRequest | None,
        source_id: UUID | None = None,
    ) -> RunView:
        if actor.user_id is None or actor.read_only:
            raise ResourceNotFoundError()
        try:
            build = runtime(self.git_sha)
        except (ValueError, OSError):
            raise RunError(503) from None
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            source = r.runs.get(source_id) if source_id else None
            if source is not None:
                if source["status"] != "succeeded" or source["result"] is None:
                    raise RunError(409)
                request = RunRequest.model_validate(source["params"]["request"])
                experiment_id = source["experiment_id"]
            assert experiment_id is not None
            assert request is not None
            if r.experiments.get(experiment_id)["status"] == "archived":
                raise RunError(409)
            plan_row = r.plan_versions.get(request.plan_version_id)
            version = r.dataset_versions.get(request.dataset_version_id)
            mapping_row = r.column_mappings.get(request.mapping_id)
            dataset = r.datasets.get(version["dataset_id"])
            if (
                plan_row["experiment_id"] != experiment_id
                or mapping_row["dataset_version_id"] != version["id"]
            ):
                raise ResourceNotFoundError()
            if r.jobs.count_pending() >= 8:
                raise RunError(429)
            try:
                plan = ExperimentPlan.model_validate(plan_row["plan"])
                mapping = ColumnMapping.model_validate(mapping_row["mapping"])
                analyses = prepare(plan, mapping, request, set(version["schema"]))
                from experimentlab_api.demo import analysis_workload

                analysis_workload(
                    version["row_count"],
                    [
                        a.n_resamples
                        for a in analyses
                        if a.method in {"bootstrap_ci", "permutation_test"}
                    ],
                )
                snapshot = plan.model_dump(mode="json")
                plan_hash = digest(snapshot)
                if len(str(snapshot).encode()) > 32768:
                    raise ValueError("Plan exceeds snapshot budget")
                locked = plan_row["locked_at"] is not None and plan_row["content_hash"] == plan_hash
                if plan_row["locked_at"] is not None and not locked:
                    raise ValueError("Locked plan hash is invalid")
                if plan.sidedness != Sidedness.TWO_SIDED and (
                    not locked
                    or any(a.method != plan.analysis_method for a in analyses)
                    or request.alpha not in (None, plan.alpha)
                ):
                    raise ValueError("One-sided inference must match a locked plan")
                params = {
                    "request": request.model_dump(mode="json"),
                    "plan": snapshot,
                    "plan_hash": plan_hash,
                    "plan_locked": locked,
                    "mapping": mapping.model_dump(mode="json"),
                    "mapping_hash": digest(mapping_row["mapping"]),
                    "dataset_sha256": version["sha256"],
                    "classification": dataset["classification"],
                    "build": build,
                    "analyses": [a.model_dump(mode="json") for a in analyses],
                }
                params["input_hash"] = digest(params)
            except (ValueError, TypeError):
                raise RunError(422) from None
            if source is not None and params != source["params"]:
                raise RunError(409)
            job = PostgresJobQueue().enqueue(
                db,
                actor=actor,
                kind="analysis.run",
                payload={"schema_version": "1.0"},
                timeout_seconds=300,
                max_attempts=3,
                run={
                    "experiment_id": experiment_id,
                    "plan_version_id": plan_row["id"],
                    "dataset_version_id": version["id"],
                    "mapping_id": mapping_row["id"],
                    "run_type": request.run_type,
                    "method": "quality"
                    if not analyses
                    else analyses[0].method
                    if len({a.method for a in analyses}) == 1
                    else "mixed_frequentist",
                    "params": params,
                    "seed": request.seed,
                    "engine_version": build["engine_version"],
                    "git_sha": build["git_sha"],
                    "lock_hash": build["lock_hash"],
                },
            )
            row = r.runs.list_page(filters={"job_id": job["id"]}, limit=1)[0]
            run_id = row["id"]
            r.audit.create(
                {
                    "entity": "run",
                    "entity_id": run_id,
                    "action": "queued",
                    "after": {
                        "job_id": str(job["id"]),
                        "classification": dataset["classification"],
                    },
                }
            )
            if source_id is not None:
                r.audit.create(
                    {
                        "entity": "run",
                        "entity_id": run_id,
                        "action": "rerun_queued",
                        "after": {
                            "source_run_id": str(source_id),
                            "input_hash": params["input_hash"],
                        },
                    }
                )
            return view(row, job)

    def get(self, actor: Actor, run_id: UUID) -> RunView:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            row = r.runs.get(run_id)
            job = r.jobs.get(row["job_id"]) if row["job_id"] else None
            return view(row, job)


def view(row: dict[str, Any], job: dict[str, Any] | None) -> RunView:
    fields = {
        key: row[key]
        for key in RunView.model_fields
        if key not in {"error_code", "classification", "parameters", "analyses"}
    }
    return RunView.model_validate(
        {
            **fields,
            "classification": row["params"]["classification"],
            "parameters": row["params"]["request"],
            "analyses": row["params"]["analyses"],
            "error_code": job["error"] if job else None,
        }
    )

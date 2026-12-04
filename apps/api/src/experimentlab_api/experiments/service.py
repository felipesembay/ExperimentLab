"""Serialized owner-scoped lifecycle mutations with atomic append-only audit."""

import json
import math
import re
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from pydantic import TypeAdapter
from sqlalchemy.engine import Engine

from experimentlab.contracts import ExperimentPlan, Sidedness
from experimentlab_api.experiments.models import (
    DecisionRequest,
    DecisionView,
    DraftPatch,
    ExperimentDetail,
    ExperimentPatch,
    ExperimentView,
    LockPlan,
    NewPlan,
    PlanChange,
    PlanDiff,
    PlanView,
    Recommendation,
)
from experimentlab_api.experiments.policy import recommend
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.runs.models import Execution, Method
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import metric_specs


class ExperimentError(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status, self.code = status, code
        super().__init__(code)


def validate_plan(plan: ExperimentPlan, *, locking: bool = False) -> None:
    try:
        metrics = metric_specs(plan)
        TypeAdapter(Method).validate_python(plan.analysis_method)
        if len(plan.arms) > 8 or plan.multiple_comparison_strategy not in {
            "holm",
            "bonferroni",
            "bh",
        }:
            raise ValueError()
        if any(
            not text.strip()
            for text in (
                plan.name,
                plan.hypothesis_null,
                plan.hypothesis_alternative,
                plan.randomization_unit,
                plan.analysis_unit,
            )
        ):
            raise ValueError()
        if (
            len(plan.name) > 200
            or not math.isfinite(plan.mde.value)
            or not math.isfinite(plan.alpha)
        ):
            raise ValueError()
        if plan.baseline is not None and not math.isfinite(plan.baseline):
            raise ValueError()
        for key in [*(m.key for m, _ in metrics.values()), *(arm.key for arm in plan.arms)]:
            if re.fullmatch(r"[a-z][a-z0-9_]{0,63}", key) is None:
                raise ValueError()
        for metric, _ in metrics.values():
            if (
                metric.type.value == "ratio"
                or not metric.column
                or re.fullmatch(r"[a-z0-9_]{1,128}", metric.column) is None
            ):
                raise ValueError()
            if metric.is_guardrail and (
                metric.tolerance is None
                or not math.isfinite(metric.tolerance)
                or metric.tolerance < 0
            ):
                raise ValueError()
            if locking:
                binary = plan.analysis_method in {
                    "two_proportion_ztest",
                    "fisher_exact",
                    "chi_square",
                    "logistic_regression",
                }
                if binary != (metric.type.value == "binary"):
                    raise ValueError()
                if (
                    plan.sidedness == Sidedness.GREATER and metric.direction.value != "increase"
                ) or (plan.sidedness == Sidedness.LESS and metric.direction.value != "decrease"):
                    raise ValueError()
        if (
            locking
            and (plan.analysis_method in {"bootstrap_ci", "chi_square"})
            and plan.sidedness != Sidedness.TWO_SIDED
        ):
            raise ValueError()
        if (
            locking
            and plan.mde.type.value == "relative"
            and (plan.baseline is None or plan.baseline <= 0)
        ):
            raise ValueError()
        encoded = json.dumps(plan.model_dump(mode="json"), allow_nan=False)
        if "\\u0000" in encoded or len(encoded.encode()) > 32768:
            raise ValueError()
    except (ValueError, TypeError):
        raise ExperimentError(422, "invalid_or_unsupported_plan") from None


def plan_view(row: dict[str, Any]) -> PlanView:
    plan = ExperimentPlan.model_validate(row["plan"])
    return PlanView.model_validate(
        {**row, "plan": plan, "current_hash": digest(plan.model_dump(mode="json"))}
    )


def latest(r: Repositories, identifier: UUID) -> dict[str, Any]:
    rows = r.plan_versions.versions(identifier, limit=1)
    if not rows:
        raise ResourceNotFoundError()
    return rows[0]


def require_active(experiment: dict[str, Any]) -> None:
    if experiment["status"] == "archived":
        raise ExperimentError(409, "experiment_archived")


def changes(before: Any, after: Any, path: str = "") -> list[PlanChange]:
    if isinstance(before, dict) and isinstance(after, dict):
        result = []
        for key in sorted(before.keys() | after.keys()):
            pointer = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in before:
                result.append(PlanChange(path=pointer, kind="added", after=after[key]))
            elif key not in after:
                result.append(PlanChange(path=pointer, kind="removed", before=before[key]))
            else:
                result.extend(changes(before[key], after[key], pointer))
        return result
    return (
        []
        if before == after
        else [PlanChange(path=path or "/", kind="changed", before=before, after=after)]
    )


class ExperimentService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create(self, actor: Actor, plan: ExperimentPlan) -> ExperimentDetail:
        validate_plan(plan)
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            experiment = r.experiments.create({"name": plan.name})
            version = r.plan_versions.create(
                {
                    "experiment_id": experiment["id"],
                    "version": 1,
                    "plan": plan.model_dump(mode="json"),
                }
            )
            r.audit.create(
                {
                    "entity": "experiment",
                    "entity_id": experiment["id"],
                    "action": "created",
                    "after": ExperimentView.model_validate(experiment).model_dump(mode="json"),
                }
            )
            self.audit_plan(r, version, "created")
            return ExperimentDetail(
                experiment=ExperimentView.model_validate(experiment), latest_plan=plan_view(version)
            )

    def get(self, actor: Actor, identifier: UUID) -> ExperimentDetail:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            return ExperimentDetail(
                experiment=ExperimentView.model_validate(r.experiments.get(identifier)),
                latest_plan=plan_view(latest(r, identifier)),
            )

    def list_experiments(self, actor: Actor, limit: int, offset: int) -> list[ExperimentView]:
        with self.engine.connect() as db:
            return [
                ExperimentView.model_validate(row)
                for row in Repositories(db, actor=actor).experiments.list_page(
                    limit=limit, offset=offset
                )
            ]

    def patch(self, actor: Actor, identifier: UUID, data: ExperimentPatch) -> ExperimentView:
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            before = r.experiments.get_for_update(identifier)
            values: dict[str, Any] = {}
            if data.name is not None:
                values["name"] = data.name.strip()
            if data.archived is not None:
                values["status"] = (
                    "archived"
                    if data.archived
                    else "locked"
                    if latest(r, identifier)["locked_at"]
                    else "draft"
                )
            after = r.experiments.update(identifier, values)
            r.audit.create(
                {
                    "entity": "experiment",
                    "entity_id": identifier,
                    "action": "updated",
                    "before": ExperimentView.model_validate(before).model_dump(mode="json"),
                    "after": ExperimentView.model_validate(after).model_dump(mode="json"),
                }
            )
            return ExperimentView.model_validate(after)

    def delete(self, actor: Actor, identifier: UUID) -> None:
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            row = r.experiments.get_for_update(identifier)
            if r.runs.has_reference(experiment_id=identifier):
                raise ExperimentError(409, "archive_experiments_with_runs")
            r.audit.create(
                {
                    "entity": "experiment",
                    "entity_id": identifier,
                    "action": "deleted",
                    "before": ExperimentView.model_validate(row).model_dump(mode="json"),
                }
            )
            r.experiments.delete(identifier)

    def versions(self, actor: Actor, identifier: UUID, limit: int, offset: int) -> list[PlanView]:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            r.experiments.get(identifier)
            return [
                plan_view(row)
                for row in r.plan_versions.versions(identifier, limit=limit, offset=offset)
            ]

    def version(self, actor: Actor, identifier: UUID, number: int) -> PlanView:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            r.experiments.get(identifier)
            return plan_view(r.plan_versions.by_number(identifier, number))

    def new_version(self, actor: Actor, identifier: UUID, data: NewPlan) -> PlanView:
        validate_plan(data.plan)
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            require_active(r.experiments.get_for_update(identifier))
            current = latest(r, identifier)
            row = r.plan_versions.create(
                {
                    "experiment_id": identifier,
                    "version": current["version"] + 1,
                    "plan": data.plan.model_dump(mode="json"),
                    "change_reason": data.change_reason.strip(),
                }
            )
            r.experiments.update(identifier, {"status": "draft"})
            self.audit_plan(r, row, "version_created")
            return plan_view(row)

    def patch_draft(
        self, actor: Actor, identifier: UUID, number: int, data: DraftPatch
    ) -> PlanView:
        validate_plan(data.plan)
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            require_active(r.experiments.get_for_update(identifier))
            row = r.plan_versions.by_number(identifier, number)
            if (
                row["locked_at"] is not None
                or latest(r, identifier)["id"] != row["id"]
                or r.runs.has_reference(plan_id=row["id"])
            ):
                raise ExperimentError(409, "create_new_plan_version")
            before = plan_view(row)
            if before.current_hash != data.expected_hash:
                raise ExperimentError(409, "stale_plan_hash")
            row = r.plan_versions.update(
                row["id"],
                {
                    "plan": data.plan.model_dump(mode="json"),
                    "change_reason": data.change_reason.strip(),
                },
            )
            self.audit_plan(r, row, "draft_updated", before.model_dump(mode="json"))
            return plan_view(row)

    def lock(self, actor: Actor, identifier: UUID, number: int, data: LockPlan) -> PlanView:
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            require_active(r.experiments.get_for_update(identifier))
            row = r.plan_versions.by_number(identifier, number)
            before = plan_view(row)
            if before.current_hash != data.expected_hash:
                raise ExperimentError(409, "stale_plan_hash")
            if row["locked_at"] is not None:
                return before
            if latest(r, identifier)["id"] != row["id"] or r.runs.has_reference(plan_id=row["id"]):
                raise ExperimentError(409, "create_new_plan_version")
            validate_plan(before.plan, locking=True)
            row = r.plan_versions.update(
                row["id"],
                {"content_hash": before.current_hash, "locked_at": sa.func.clock_timestamp()},
            )
            r.experiments.update(identifier, {"status": "locked"})
            self.audit_plan(r, row, "locked", before.model_dump(mode="json"))
            return plan_view(row)

    def diff(self, actor: Actor, identifier: UUID, before: int, after: int) -> PlanDiff:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            r.experiments.get(identifier)
            a, b = (
                plan_view(r.plan_versions.by_number(identifier, before)),
                plan_view(r.plan_versions.by_number(identifier, after)),
            )
            return PlanDiff(
                before_version=before,
                after_version=after,
                before_hash=a.current_hash,
                after_hash=b.current_hash,
                changes=changes(a.plan.model_dump(mode="json"), b.plan.model_dump(mode="json")),
            )

    def audit(
        self, actor: Actor, identifier: UUID, limit: int, offset: int
    ) -> list[dict[str, Any]]:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            r.experiments.get(identifier)
            return r.audit.for_experiment(identifier, limit, offset)

    @staticmethod
    def audit_plan(
        r: Repositories, row: dict[str, Any], action: str, before: dict[str, Any] | None = None
    ) -> None:
        r.audit.create(
            {
                "entity": "plan_version",
                "entity_id": row["id"],
                "action": action,
                **({"before": before} if before is not None else {}),
                "after": plan_view(row).model_dump(mode="json"),
            }
        )

    def recommendation(self, actor: Actor, identifier: UUID, run_id: UUID) -> Recommendation:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            experiment = r.experiments.get(identifier)
            row = r.runs.get(run_id)
            return self.evaluate(r, experiment, row)

    @staticmethod
    def evaluate(
        r: Repositories, experiment: dict[str, Any], row: dict[str, Any]
    ) -> Recommendation:
        if row["experiment_id"] != experiment["id"]:
            raise ResourceNotFoundError()
        if row["status"] != "succeeded" or row["result"] is None:
            raise ExperimentError(409, "analysis_not_complete")
        execution = Execution.model_validate(row["result"])
        plan_row = r.plan_versions.get(row["plan_version_id"])
        if plan_row["locked_at"] and plan_row["content_hash"] != digest(
            ExperimentPlan.model_validate(plan_row["plan"]).model_dump(mode="json")
        ):
            raise ExperimentError(409, "invalid_plan_hash")
        return recommend(
            row,
            execution,
            superseded=latest(r, experiment["id"])["id"] != plan_row["id"],
            archived=experiment["status"] == "archived",
        )

    def decision(self, actor: Actor, identifier: UUID, data: DecisionRequest) -> DecisionView:
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            experiment = r.experiments.get_for_update(identifier)
            require_active(experiment)
            run = r.runs.get_for_update(data.run_id)
            result = self.evaluate(r, experiment, run)
            if data.decision is not None and data.decision != result.recommendation:
                raise ExperimentError(409, "decision_does_not_match_evidence")
            row = r.decisions.create(
                {
                    "experiment_id": identifier,
                    "run_id": data.run_id,
                    "decision": result.recommendation,
                    "rationale": data.rationale.strip(),
                    "policy_version": result.policy_version,
                    "evidence": result.model_dump(mode="json"),
                }
            )
            r.experiments.update(identifier, {"status": "decided"})
            r.audit.create(
                {
                    "entity": "decision",
                    "entity_id": row["id"],
                    "action": "recorded",
                    "after": DecisionView.model_validate(row).model_dump(mode="json"),
                }
            )
            return DecisionView.model_validate(row)

    def decisions(
        self, actor: Actor, identifier: UUID, limit: int, offset: int
    ) -> list[DecisionView]:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            r.experiments.get(identifier)
            return [
                DecisionView.model_validate(row)
                for row in r.decisions.list_page(
                    filters={"experiment_id": identifier}, limit=limit, offset=offset
                )
            ]

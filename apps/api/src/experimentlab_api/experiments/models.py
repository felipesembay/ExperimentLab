"""Experiment lifecycle, immutable plan versions, diffs and decision contracts."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from experimentlab.contracts import ExperimentPlan
from experimentlab_api.runs.models import Contract

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]*$"),
]
Reason = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]*$"),
]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Decision = Literal["ship", "do_not_ship", "iterate", "inconclusive", "invalid_experiment"]


class ExperimentCreate(Contract):
    plan: ExperimentPlan


class ExperimentPatch(Contract):
    name: Name | None = None
    archived: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def not_empty(self) -> "ExperimentPatch":
        if self.name is None and self.archived is None:
            raise ValueError("Empty patch")
        return self


class NewPlan(Contract):
    plan: ExperimentPlan
    change_reason: Reason


class DraftPatch(NewPlan):
    expected_hash: Hash


class LockPlan(Contract):
    expected_hash: Hash


class ExperimentView(Contract):
    id: UUID
    owner_id: UUID
    name: str
    status: str
    created_at: datetime


class PlanView(Contract):
    id: UUID
    experiment_id: UUID
    version: int
    plan: ExperimentPlan
    content_hash: str | None
    current_hash: str
    locked_at: datetime | None
    change_reason: str | None
    created_at: datetime


class ExperimentDetail(Contract):
    experiment: ExperimentView
    latest_plan: PlanView


class ExperimentList(Contract):
    experiments: list[ExperimentView]


class PlanList(Contract):
    plan_versions: list[PlanView]


class PlanChange(Contract):
    path: str
    kind: Literal["added", "removed", "changed"]
    before: Any = None
    after: Any = None


class PlanDiff(Contract):
    before_version: int
    after_version: int
    before_hash: str
    after_hash: str
    changes: list[PlanChange]


class Recommendation(Contract):
    policy_version: Literal["mvp-1.0"] = "mvp-1.0"
    run_id: UUID
    plan_version_id: UUID
    classification: str
    input_hash: str
    recommendation: Decision
    reasons: tuple[str, ...]
    evidence: dict[str, Any]


class DecisionRequest(Contract):
    run_id: UUID
    rationale: Reason
    decision: Decision | None = None


class DecisionView(Contract):
    id: UUID
    experiment_id: UUID
    run_id: UUID
    decision: Decision
    rationale: str
    decided_by: UUID
    created_at: datetime
    policy_version: str
    evidence: dict[str, Any]


class DecisionList(Contract):
    decisions: list[DecisionView]


class AuditView(Contract):
    id: int
    actor_id: UUID | None
    entity: str
    entity_id: UUID
    action: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    at: datetime


class AuditList(Contract):
    events: list[AuditView]

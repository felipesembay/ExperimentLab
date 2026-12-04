"""Experiment/plan/decision routes; authentication and CSRF remain global."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response
from starlette.types import ASGIApp

from experimentlab_api.auth.http import require_user
from experimentlab_api.auth.http import service as auth_service
from experimentlab_api.body_limits import JsonBodyLimitMiddleware
from experimentlab_api.experiments.models import (
    AuditList,
    DecisionList,
    DecisionRequest,
    DecisionView,
    DraftPatch,
    ExperimentCreate,
    ExperimentDetail,
    ExperimentList,
    ExperimentPatch,
    ExperimentView,
    LockPlan,
    NewPlan,
    PlanDiff,
    PlanList,
    PlanView,
    Recommendation,
)
from experimentlab_api.experiments.service import ExperimentService

router = APIRouter(prefix="/api/v1/experiments", tags=["experiments"])
Number = Annotated[int, Path(ge=1)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def service(request: Request) -> ExperimentService:
    return ExperimentService(auth_service(request).engine)


@router.post("", status_code=201, response_model=ExperimentDetail)
def create(data: ExperimentCreate, request: Request) -> ExperimentDetail:
    return service(request).create(require_user(request), data.plan)


@router.get("", response_model=ExperimentList)
def listing(request: Request, limit: Limit = 50, offset: Offset = 0) -> ExperimentList:
    return ExperimentList(
        experiments=service(request).list_experiments(require_user(request), limit, offset)
    )


@router.get("/{identifier}", response_model=ExperimentDetail)
def detail(identifier: UUID, request: Request) -> ExperimentDetail:
    return service(request).get(require_user(request), identifier)


@router.patch("/{identifier}", response_model=ExperimentView)
def patch(identifier: UUID, data: ExperimentPatch, request: Request) -> ExperimentView:
    return service(request).patch(require_user(request), identifier, data)


@router.delete("/{identifier}", status_code=204)
def delete(identifier: UUID, request: Request) -> Response:
    service(request).delete(require_user(request), identifier)
    return Response(status_code=204)


@router.get("/{identifier}/plan-versions", response_model=PlanList)
def versions(identifier: UUID, request: Request, limit: Limit = 50, offset: Offset = 0) -> PlanList:
    return PlanList(
        plan_versions=service(request).versions(require_user(request), identifier, limit, offset)
    )


@router.post("/{identifier}/plan-versions", status_code=201, response_model=PlanView)
def new_version(identifier: UUID, data: NewPlan, request: Request) -> PlanView:
    return service(request).new_version(require_user(request), identifier, data)


@router.get("/{identifier}/plan-versions/{number}", response_model=PlanView)
def version(identifier: UUID, number: Number, request: Request) -> PlanView:
    return service(request).version(require_user(request), identifier, number)


@router.patch("/{identifier}/plan-versions/{number}", response_model=PlanView)
def draft(identifier: UUID, number: Number, data: DraftPatch, request: Request) -> PlanView:
    return service(request).patch_draft(require_user(request), identifier, number, data)


@router.post("/{identifier}/plan-versions/{number}/lock", response_model=PlanView)
def lock(identifier: UUID, number: Number, data: LockPlan, request: Request) -> PlanView:
    return service(request).lock(require_user(request), identifier, number, data)


@router.get("/{identifier}/plan-versions/{before}/diff/{after}", response_model=PlanDiff)
def diff(
    identifier: UUID,
    before: Annotated[int, Path(ge=1)],
    after: Annotated[int, Path(ge=1)],
    request: Request,
) -> PlanDiff:
    return service(request).diff(require_user(request), identifier, before, after)


@router.get("/{identifier}/audit", response_model=AuditList)
def audit(identifier: UUID, request: Request, limit: Limit = 50, offset: Offset = 0) -> AuditList:
    return AuditList(
        events=service(request).audit(require_user(request), identifier, limit, offset)
    )


@router.get("/{identifier}/runs/{run_id}/recommendation", response_model=Recommendation)
def recommendation(identifier: UUID, run_id: UUID, request: Request) -> Recommendation:
    return service(request).recommendation(require_user(request), identifier, run_id)


@router.post("/{identifier}/decisions", status_code=201, response_model=DecisionView)
def record(identifier: UUID, data: DecisionRequest, request: Request) -> DecisionView:
    return service(request).decision(require_user(request), identifier, data)


@router.get("/{identifier}/decisions", response_model=DecisionList)
def decisions(
    identifier: UUID, request: Request, limit: Limit = 50, offset: Offset = 0
) -> DecisionList:
    return DecisionList(
        decisions=service(request).decisions(require_user(request), identifier, limit, offset)
    )


class ExperimentBodyLimitMiddleware(JsonBodyLimitMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(
            app,
            lambda path: (
                path == "/api/v1/experiments"
                or (path.startswith("/api/v1/experiments/") and not path.endswith("/runs"))
            ),
            methods=frozenset({"POST", "PATCH"}),
        )

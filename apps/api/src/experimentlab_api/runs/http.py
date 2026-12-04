"""Authorized run enqueue/polling; streamed request bodies use a fixed JSON budget."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from starlette.types import ASGIApp

from experimentlab_api.auth.http import require_user
from experimentlab_api.auth.http import service as auth_service
from experimentlab_api.body_limits import JsonBodyLimitMiddleware
from experimentlab_api.runs.exports import ExportFormat, ExportService
from experimentlab_api.runs.history import (
    History,
    HistoryService,
    ReplayRequest,
    RunComparison,
    RunType,
    Status,
)
from experimentlab_api.runs.models import RunRequest, RunView
from experimentlab_api.runs.service import RunError, RunService

router = APIRouter(prefix="/api/v1", tags=["runs"])


def service(request: Request) -> RunService:
    return RunService(auth_service(request).engine, request.app.state.config.git_sha)


@router.post("/experiments/{identifier}/runs", status_code=202, response_model=RunView)
def enqueue(identifier: UUID, data: RunRequest, request: Request) -> RunView:
    return service(request).enqueue(require_user(request), identifier, data)


@router.get("/runs", response_model=History)
def history(
    request: Request,
    experiment_id: UUID | None = None,
    status: Status | None = None,
    run_type: RunType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> History:
    return HistoryService(auth_service(request).engine).list_runs(
        require_user(request),
        experiment_id=experiment_id,
        status=status,
        run_type=run_type,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/compare", response_model=RunComparison)
def compare(
    request: Request, ids: Annotated[list[UUID], Query(min_length=2, max_length=10)]
) -> RunComparison:
    actor = require_user(request)
    if len(set(ids)) != len(ids):
        raise RunError(422)
    return HistoryService(auth_service(request).engine).compare(actor, ids)


@router.post("/runs/{identifier}/rerun", status_code=202, response_model=RunView)
def rerun(identifier: UUID, request: Request, data: ReplayRequest | None = None) -> RunView:
    return service(request).rerun(require_user(request), identifier)


@router.get(
    "/runs/{identifier}/export",
    response_class=Response,
    responses={200: {"content": {"application/json": {}, "text/csv": {}, "text/markdown": {}}}},
)
def export(identifier: UUID, request: Request, format: ExportFormat = "json") -> Response:
    content = ExportService(auth_service(request).engine).export(
        require_user(request), identifier, format
    )
    media = {"json": "application/json", "csv": "text/csv", "md": "text/markdown"}[format]
    return Response(
        content,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="analysis-{identifier}.{format}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/runs/{identifier}", response_model=RunView)
def get(identifier: UUID, request: Request) -> RunView:
    return service(request).get(require_user(request), identifier)


class RunBodyLimitMiddleware(JsonBodyLimitMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(
            app,
            lambda path: (
                (path.startswith("/api/v1/experiments/") and path.endswith("/runs"))
                or (path.startswith("/api/v1/runs/") and path.endswith("/rerun"))
            ),
        )

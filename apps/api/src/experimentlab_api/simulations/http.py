"""Authenticated, CSRF-guarded bounded synthetic jobs; no raw data inputs."""

from uuid import UUID

from fastapi import APIRouter, Request
from starlette.types import ASGIApp

from experimentlab_api.auth.http import require_user
from experimentlab_api.auth.http import service as auth_service
from experimentlab_api.body_limits import JsonBodyLimitMiddleware
from experimentlab_api.simulations.models import SimulationRequest, SimulationView
from experimentlab_api.simulations.service import SimulationService

router = APIRouter(prefix="/api/v1/simulations", tags=["simulations"])


def service(request: Request) -> SimulationService:
    return SimulationService(auth_service(request).engine, request.app.state.config.git_sha)


@router.post("", status_code=202, response_model=SimulationView)
def enqueue(data: SimulationRequest, request: Request) -> SimulationView:
    return service(request).enqueue(require_user(request), data)


@router.get("/{identifier}", response_model=SimulationView)
def get(identifier: UUID, request: Request) -> SimulationView:
    return service(request).get(require_user(request), identifier)


class SimulationBodyLimitMiddleware(JsonBodyLimitMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app, lambda path: path == "/api/v1/simulations")

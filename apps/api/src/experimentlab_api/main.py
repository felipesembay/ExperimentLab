"""ASGI application factory: uvicorn experimentlab_api.main:create_app --factory."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from importlib.metadata import version
from threading import Lock
from time import perf_counter
from typing import Literal
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import Response

from experimentlab_api.auth.http import AuthBodyLimitMiddleware, guard, router
from experimentlab_api.auth.service import AuthError, AuthService
from experimentlab_api.datasets.http import DatasetBodyLimitMiddleware
from experimentlab_api.datasets.http import router as dataset_router
from experimentlab_api.datasets.models import UploadSettings
from experimentlab_api.errors import Problem, problem_response, register_error_handlers
from experimentlab_api.experiments.http import ExperimentBodyLimitMiddleware
from experimentlab_api.experiments.http import router as experiment_router
from experimentlab_api.logging import configure_logging
from experimentlab_api.power.http import PowerBodyLimitMiddleware
from experimentlab_api.power.http import router as power_router
from experimentlab_api.runs.http import RunBodyLimitMiddleware
from experimentlab_api.runs.http import router as run_router
from experimentlab_api.settings import Settings
from experimentlab_api.simulations.http import SimulationBodyLimitMiddleware
from experimentlab_api.simulations.http import router as simulation_router
from experimentlab_api.storage import ObjectStorage


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Version(BaseModel):
    api_version: str
    engine_version: str
    git_sha: str | None


class DeploymentCapabilities(BaseModel):
    environment: Literal["local", "dev", "demo"]
    registration_enabled: bool
    uploads_enabled: bool
    jobs_per_24h: int | None
    max_pending_jobs: int | None


def create_app(
    settings: Settings | None = None,
    *,
    auth: AuthService | None = None,
    storage: ObjectStorage | None = None,
    upload_limits: UploadSettings | None = None,
) -> FastAPI:
    config = settings if settings is not None else Settings()
    configure_logging(config.log_level)
    api_version = version("experimentlab-api")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        if app.state.owns_auth_engine:
            app.state.auth_service.engine.dispose()

    app = FastAPI(
        lifespan=lifespan,
        title="ExperimentLab API",
        version=api_version,
        docs_url="/api/v1/docs",
        redoc_url=None,
        openapi_url="/api/v1/openapi.json",
        responses={
            code: {"content": {"application/problem+json": {"schema": Problem.model_json_schema()}}}
            for code in (401, 403, 404, 405, 409, 413, 422, 429, 500, 503)
        },
    )
    app.state.settings = config
    app.state.config = config
    app.state.auth_service = auth
    app.state.auth_lock = Lock()
    app.state.owns_auth_engine = False
    app.state.dataset_lock = Lock()
    app.state.dataset_service = None
    app.state.object_storage = storage
    app.state.upload_limits = upload_limits if upload_limits is not None else UploadSettings()
    register_error_handlers(app)
    app.add_middleware(AuthBodyLimitMiddleware)
    app.add_middleware(DatasetBodyLimitMiddleware, limits=app.state.upload_limits)
    app.include_router(router)
    app.include_router(dataset_router)
    app.include_router(power_router)
    app.include_router(run_router)
    app.include_router(experiment_router)
    app.include_router(simulation_router)
    app.add_middleware(SimulationBodyLimitMiddleware)
    app.add_middleware(ExperimentBodyLimitMiddleware)
    app.add_middleware(PowerBodyLimitMiddleware)
    app.add_middleware(RunBodyLimitMiddleware)

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Generate locally: incoming header values may contain secrets or arbitrary text.
        request_id = str(uuid4())
        request.state.request_id = request_id
        tokens = structlog.contextvars.bind_contextvars(request_id=request_id)
        start = perf_counter()
        logger = structlog.get_logger()
        try:
            try:
                from experimentlab_api.demo import admission, transport

                if request.url.path.startswith("/api/v1"):
                    transport(request, config)
                if request.url.path.startswith("/api/v1") and request.url.path not in {
                    "/api/v1/health",
                    "/api/v1/version",
                    "/api/v1/deployment",
                    "/api/v1/docs",
                    "/api/v1/openapi.json",
                }:
                    await run_in_threadpool(guard, request)
                admission(request, config)
                response = await call_next(request)
            except AuthError as exc:
                response = problem_response(
                    request,
                    exc.status,
                    "The request could not be completed.",
                    {"Retry-After": "60"} if exc.status == 429 else None,
                )
            except SQLAlchemyError:
                logger.error("database_unavailable")
                response = problem_response(request, 503, "The request could not be completed.")
            except Exception:
                logger.error("request_failed")
                response = problem_response(request, 500, "An unexpected server error occurred.")
            response.headers["X-Request-ID"] = request_id
            response.headers["Cache-Control"] = "no-store"
            route = request.scope.get("route")
            logger.info(
                "request_completed",
                method=request.method,
                route=getattr(route, "path", "unmatched"),
                status=response.status_code,
                duration_ms=round((perf_counter() - start) * 1000, 3),
            )
            return response
        finally:
            structlog.contextvars.reset_contextvars(**tokens)

    @app.get("/api/v1/health", tags=["system"])
    async def health() -> Health:
        """Process liveness only; does not claim database or worker readiness."""
        return Health()

    @app.get("/api/v1/deployment", tags=["system"])
    async def deployment() -> DeploymentCapabilities:
        return DeploymentCapabilities(
            environment=config.env,
            registration_enabled=config.env != "demo",
            uploads_enabled=config.env != "demo",
            jobs_per_24h=config.demo_jobs_per_24h if config.env == "demo" else None,
            max_pending_jobs=config.demo_max_pending_jobs if config.env == "demo" else None,
        )

    @app.get("/api/v1/version", tags=["system"])
    async def versions() -> Version:
        return Version(
            api_version=api_version,
            engine_version=version("experimentlab"),
            git_sha=config.git_sha,
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.cors_allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        expose_headers=["X-Request-ID"],
    )
    return app

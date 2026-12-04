"""ASGI application factory: uvicorn experimentlab_api.main:create_app --factory."""

from collections.abc import Awaitable, Callable
from importlib.metadata import version
from time import perf_counter
from typing import Literal
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from pydantic import BaseModel
from starlette.responses import Response

from experimentlab_api.errors import Problem, problem_response, register_error_handlers
from experimentlab_api.logging import configure_logging
from experimentlab_api.settings import Settings


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Version(BaseModel):
    api_version: str
    engine_version: str
    git_sha: str | None


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
    configure_logging(config.log_level)
    api_version = version("experimentlab-api")
    app = FastAPI(
        title="ExperimentLab API",
        version=api_version,
        docs_url="/api/v1/docs",
        redoc_url=None,
        openapi_url="/api/v1/openapi.json",
        responses={
            code: {"content": {"application/problem+json": {"schema": Problem.model_json_schema()}}}
            for code in (404, 405, 422, 500)
        },
    )
    app.state.settings = config
    register_error_handlers(app)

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
                response = await call_next(request)
            except Exception:
                logger.error("request_failed")
                response = problem_response(request, 500, "An unexpected server error occurred.")
            response.headers["X-Request-ID"] = request_id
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

    @app.get("/api/v1/version", tags=["system"])
    async def versions() -> Version:
        return Version(
            api_version=api_version,
            engine_version=version("experimentlab"),
            git_sha=config.git_sha,
        )

    return app

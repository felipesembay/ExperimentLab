"""RFC 9457 errors; no submitted values or exception messages in responses."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from experimentlab_api.auth.service import AuthError
from experimentlab_api.datasets.conversion import DatasetError
from experimentlab_api.experiments.service import ExperimentError
from experimentlab_api.power.service import PowerInputError
from experimentlab_api.repositories import ResourceNotFoundError
from experimentlab_api.runs.service import RunError
from experimentlab_api.storage import ObjectTooLargeError, StorageError


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str
    request_id: str


def problem_response(
    request: Request, status: int, detail: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    try:
        title = HTTPStatus(status).phrase
    except ValueError:
        title = "Request failed"
    request_id = request.state.request_id
    problem = Problem(
        title=title,
        status=status,
        detail=detail,
        instance=f"urn:uuid:{request_id}",
        request_id=request_id,
    )
    return JSONResponse(
        problem.model_dump(),
        status_code=status,
        media_type="application/problem+json",
        headers={**(headers or {}), "X-Request-ID": request_id},
    )


def register_error_handlers(app: FastAPI) -> None:
    async def http_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, HTTPException)
        return problem_response(
            request, exc.status_code, "The request could not be completed.", exc.headers
        )

    async def validation_error(request: Request, exc: Exception) -> JSONResponse:
        return problem_response(request, 422, "The request does not match the expected schema.")

    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)

    async def not_found(request: Request, exc: Exception) -> JSONResponse:
        return problem_response(request, 404, "The request could not be completed.")

    app.add_exception_handler(ResourceNotFoundError, not_found)

    async def authentication_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, AuthError)
        return problem_response(
            request,
            exc.status,
            "The request could not be completed.",
            {"Retry-After": "60"} if exc.status == 429 else None,
        )

    app.add_exception_handler(AuthError, authentication_error)

    async def dataset_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, DatasetError)
        return problem_response(request, exc.status, exc.code)

    async def storage_error(request: Request, exc: Exception) -> JSONResponse:
        status = 413 if isinstance(exc, ObjectTooLargeError) else 503
        return problem_response(
            request, status, "The dataset storage operation could not be completed."
        )

    app.add_exception_handler(DatasetError, dataset_error)
    app.add_exception_handler(StorageError, storage_error)

    async def power_error(request: Request, exc: Exception) -> JSONResponse:
        return problem_response(
            request, 422, "Prospective design is invalid, unreachable or outside API limits."
        )

    app.add_exception_handler(PowerInputError, power_error)

    async def run_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RunError)
        return problem_response(
            request,
            exc.status,
            "The run request could not be completed.",
            {"Retry-After": "60"} if exc.status == 429 else None,
        )

    app.add_exception_handler(RunError, run_error)

    async def experiment_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, ExperimentError)
        return problem_response(request, exc.status, exc.code)

    app.add_exception_handler(ExperimentError, experiment_error)

"""RFC 9457 errors; no submitted values or exception messages in responses."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from experimentlab_api.repositories import ResourceNotFoundError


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

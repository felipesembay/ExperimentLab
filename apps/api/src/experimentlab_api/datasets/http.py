"""HTTP adapters; ingestion and persistence live in the dataset service."""

from tempfile import TemporaryFile
from threading import BoundedSemaphore
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from experimentlab_api.auth.http import current_actor, demo_actor, require_user
from experimentlab_api.auth.http import service as auth_service
from experimentlab_api.datasets.conversion import DatasetError
from experimentlab_api.datasets.models import (
    ColumnMapping,
    DatasetDetail,
    DatasetList,
    MappingInfo,
    MappingList,
    PreviewResult,
    UploadMetadata,
    UploadResult,
    UploadSettings,
)
from experimentlab_api.datasets.service import DatasetService
from experimentlab_api.errors import problem_response
from experimentlab_api.repositories import Actor
from experimentlab_api.storage import ObjectStorage, StorageError
from experimentlab_api.storage.settings import build_storage

router = APIRouter(prefix="/api/v1", tags=["datasets"])
UPLOAD = "/api/v1/datasets/uploads"


def service(request: Request) -> DatasetService:
    with request.app.state.dataset_lock:
        if request.app.state.dataset_service is None:
            try:
                engine = auth_service(request).engine
                storage = cast(ObjectStorage | None, request.app.state.object_storage)
                request.app.state.dataset_service = DatasetService(
                    engine,
                    storage if storage is not None else build_storage(),
                    request.app.state.upload_limits,
                )
            except (ValidationError, StorageError, OSError):
                raise DatasetError(503, "storage_unavailable") from None
        return cast(DatasetService, request.app.state.dataset_service)


def read_actor(request: Request) -> Actor:
    actor = current_actor(request)
    return demo_actor(request) if actor.user_id is None else actor


@router.post(
    "/datasets/uploads",
    status_code=201,
    response_model=UploadResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file", "name", "classification"],
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "name": {"type": "string", "maxLength": 200},
                            "classification": {
                                "type": "string",
                                "enum": ["experimental", "observational", "synthetic"],
                            },
                            "license": {"type": "string", "maxLength": 500},
                        },
                    }
                }
            },
        }
    },
)
async def upload(request: Request) -> dict[str, Any]:
    actor = require_user(request)  # Also guarded before any request body is staged.
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data;"):
        raise HTTPException(415)
    async with request.form(max_files=1, max_fields=3, max_part_size=4096) as form:
        values = form.multi_items()
        if len({key for key, _ in values}) != len(values) or set(form) - {
            "file",
            "name",
            "classification",
            "license",
        }:
            raise HTTPException(422)
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise HTTPException(422)
        try:
            metadata = UploadMetadata.model_validate(
                {key: value for key, value in values if key != "file"}
            )
        except ValidationError:
            raise HTTPException(422) from None
        datasets = await run_in_threadpool(service, request)
        return await run_in_threadpool(
            datasets.upload,
            actor,
            file.file,
            file.filename or "",
            file.content_type or "",
            metadata,
        )


@router.get("/datasets", response_model=DatasetList)
def datasets(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    return {"datasets": service(request).list_datasets(read_actor(request), limit, offset)}


@router.get("/datasets/{identifier}", response_model=DatasetDetail)
def dataset(identifier: UUID, request: Request) -> dict[str, Any]:
    return service(request).dataset(read_actor(request), identifier)


@router.get("/dataset-versions/{identifier}/preview", response_model=PreviewResult)
def preview(
    identifier: UUID, request: Request, limit: Annotated[int, Query(ge=1, le=50)] = 20
) -> dict[str, Any]:
    return service(request).preview(read_actor(request), identifier, limit)


@router.put("/dataset-versions/{identifier}/mapping", status_code=201, response_model=MappingInfo)
def mapping(identifier: UUID, data: ColumnMapping, request: Request) -> dict[str, Any]:
    return service(request).mapping(require_user(request), identifier, data)


@router.get("/dataset-versions/{identifier}/mapping", response_model=MappingList)
def mappings(
    identifier: UUID,
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    return {"mappings": service(request).mappings(read_actor(request), identifier, limit, offset)}


class DatasetBodyLimitMiddleware:
    """Stage bounded bodies before multipart parsing, cleaning on disconnect/error.

    This runs inside the global auth guard. An oversized multipart never creates
    multipart spools; the sole private staging file is closed on every exit.
    """

    def __init__(self, app: ASGIApp, limits: UploadSettings) -> None:
        self.app = app
        self.limits = limits
        self.slots = BoundedSemaphore(limits.concurrent_uploads)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not (
            (path == UPLOAD and scope.get("method") == "POST")
            or (
                path.startswith("/api/v1/dataset-versions/")
                and path.endswith("/mapping")
                and scope.get("method") == "PUT"
            )
        ):
            await self.app(scope, receive, send)
            return
        is_upload = path == UPLOAD
        if is_upload and not self.slots.acquire(blocking=False):
            response = problem_response(
                Request(scope), 429, "Upload capacity is busy.", {"Retry-After": "1"}
            )
            await response(scope, receive, send)
            return
        try:
            await self.stage(scope, receive, send, is_upload=is_upload)
        finally:
            if is_upload:
                self.slots.release()

    async def stage(self, scope: Scope, receive: Receive, send: Send, *, is_upload: bool) -> None:
        maximum = self.limits.max_bytes + 65536 if is_upload else 65536
        with TemporaryFile("w+b") as staged:
            size = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body = message.get("body", b"")
                size += len(body)
                if size > maximum:
                    response = problem_response(
                        Request(scope), 413, "The request exceeds the configured limits."
                    )
                    await response(scope, receive, send)
                    return
                await run_in_threadpool(staged.write, body)
                if not message.get("more_body", False):
                    break
            staged.seek(0)
            complete = False

            async def replay() -> Message:
                nonlocal complete
                if complete:
                    return await receive()
                chunk = await run_in_threadpool(staged.read, 65536)
                complete = not chunk
                return {"type": "http.request", "body": chunk, "more_body": not complete}

            await self.app(scope, replay, send)

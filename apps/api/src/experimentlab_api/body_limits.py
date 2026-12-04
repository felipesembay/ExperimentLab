"""Actual streamed JSON budgets, applied inside authentication middleware."""

from collections.abc import Callable
from tempfile import TemporaryFile

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from experimentlab_api.errors import problem_response


class JsonBodyLimitMiddleware:
    """Cap actual streamed JSON bytes before the parser, after the auth guard."""

    def __init__(
        self,
        app: ASGIApp,
        path_filter: Callable[[str], bool],
        *,
        methods: frozenset[str] = frozenset({"POST"}),
    ) -> None:
        self.app = app
        self.path_filter = path_filter
        self.methods = methods

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope.get("method") not in self.methods
            or not self.path_filter(scope.get("path", ""))
        ):
            await self.app(scope, receive, send)
            return
        with TemporaryFile("w+b") as source:
            size = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                size += len(chunk)
                if size > 16384:
                    response = problem_response(
                        Request(scope), 413, "JSON request exceeds configured limits."
                    )
                    await response(scope, receive, send)
                    return
                await run_in_threadpool(source.write, chunk)
                if not message.get("more_body", False):
                    break
            source.seek(0)
            sent = False

            async def replay() -> Message:
                nonlocal sent
                if sent:
                    return await receive()
                sent = True
                return {"type": "http.request", "body": source.read(), "more_body": False}

            await self.app(scope, replay, send)

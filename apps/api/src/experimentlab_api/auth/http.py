"""HTTP adapters and reusable trusted actor dependencies; no client owner IDs."""

from __future__ import annotations

from typing import Any, Literal, cast

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from experimentlab_api.auth.service import AuthError, AuthService, Session
from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.curation.public import DemoDataset, DemoWorkspace, examples
from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.power.policy import POWER_PATHS
from experimentlab_api.repositories import Actor, Repositories

router = APIRouter(prefix="/api/v1", tags=["auth"])
UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})
CREDENTIAL_PATHS = frozenset({"/api/v1/auth/register", "/api/v1/auth/login"})


def service(request: Request) -> AuthService:
    with request.app.state.auth_lock:
        if request.app.state.auth_service is None:
            try:
                settings = AuthSettings(environment=request.app.state.config.env)
                database = DatabaseSettings()
                engine = create_engine(
                    database.database_url.get_secret_value(),
                    hide_parameters=True,
                    pool_pre_ping=True,
                    connect_args={"connect_timeout": 5},
                )
                request.app.state.auth_service = AuthService(engine, settings)
                request.app.state.owns_auth_engine = True
            except (ValidationError, SQLAlchemyError):
                raise AuthError(503) from None
        return cast(AuthService, request.app.state.auth_service)


def guard(request: Request) -> None:
    auth = service(request)
    peer = request.client.host if request.client else "unknown"
    auth.rate("request-ip", peer, auth.settings.request_ip_limit)
    if request.url.path in CREDENTIAL_PATHS and request.method == "POST":
        auth.rate("credential-ip", peer, auth.settings.login_ip_limit)
    if request.url.path == "/api/v1/auth/csrf":
        auth.rate("csrf-ip", peer, 30)
    cookie = request.cookies.get(auth.settings.cookie_name)
    session = auth.resolve(cookie)
    actor = Actor(session.user_id) if session and session.user_id else Actor(None, read_only=True)
    request.state.actor = actor
    request.state.auth_session = session
    if actor.user_id:
        auth.rate("request-user", str(actor.user_id), auth.settings.request_user_limit)
    if request.method in UNSAFE:
        if request.headers.get("origin") not in request.app.state.config.cors_allowed_origins:
            raise AuthError(403)
        pure_power = request.method == "POST" and request.url.path in POWER_PATHS
        if request.url.path not in CREDENTIAL_PATHS and not pure_power and actor.user_id is None:
            raise AuthError(401)
        with auth.engine.begin() as db:
            auth.require_csrf(db, cookie, request.headers.get("x-csrf-token"))


def current_actor(request: Request) -> Actor:
    """Use as a dependency on public-read routes; derived by the global API guard."""
    return cast(Actor, request.state.actor)


def require_user(request: Request) -> Actor:
    actor = current_actor(request)
    if actor.user_id is None:
        raise AuthError(401)
    if actor.read_only:
        raise AuthError(403)
    return actor


def demo_actor(request: Request) -> Actor:
    return Actor(service(request).settings.demo_owner_id, read_only=True)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=1, max_length=128)


class Registration(Credentials):
    password: SecretStr = Field(min_length=12, max_length=128)
    locale: Literal["en", "pt-BR"] = "en"


def set_cookie(response: Response, auth: AuthService, token: str, *, preauth: bool = False) -> None:
    response.set_cookie(
        auth.settings.cookie_name,
        token,
        httponly=True,
        secure=auth.settings.cookie_secure,
        samesite="lax",
        path="/",
        max_age=600 if preauth else auth.settings.lifetime_seconds,
    )


@router.get("/auth/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    auth = service(request)
    cookie, token = auth.bootstrap(request.cookies.get(auth.settings.cookie_name))
    set_cookie(response, auth, cookie, preauth=current_actor(request).user_id is None)
    return {"csrf_token": token}


@router.post("/auth/register", status_code=202)
def register(data: Registration, request: Request) -> dict[str, str]:
    auth = service(request)
    email = str(data.email).lower()
    auth.rate("registration-identity", email, auth.settings.login_identity_limit)
    auth.register(
        request.cookies.get(auth.settings.cookie_name),
        request.headers.get("x-csrf-token"),
        email,
        data.password.get_secret_value(),
        data.locale,
    )
    return {"status": "accepted"}


@router.post("/auth/login")
def login(data: Credentials, request: Request, response: Response) -> dict[str, str]:
    auth = service(request)
    email = str(data.email).lower()
    auth.rate("login-identity", email, auth.settings.login_identity_limit)
    token = auth.login(
        request.cookies.get(auth.settings.cookie_name),
        request.headers.get("x-csrf-token"),
        email,
        data.password.get_secret_value(),
    )
    set_cookie(response, auth, token)
    return {"csrf_token": auth.csrf(token)}


@router.post("/auth/logout", status_code=204)
@router.post("/auth/logout-all", status_code=204)
def logout(request: Request) -> Response:
    auth = service(request)
    auth.logout(
        request.cookies.get(auth.settings.cookie_name),
        request.headers.get("x-csrf-token"),
        all_sessions=request.url.path.endswith("logout-all"),
    )
    response = Response(status_code=204)
    response.delete_cookie(
        auth.settings.cookie_name,
        path="/",
        secure=auth.settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/auth/session")
def session_state(request: Request) -> dict[str, Any]:
    actor = current_actor(request)
    if actor.user_id is None:
        return {"authenticated": False, "read_only": True, "user": None}
    auth = service(request)
    with auth.engine.connect() as db:
        user = Repositories(db, actor=actor).users.get(actor.user_id)
    session = cast(Session, request.state.auth_session)
    return {
        "authenticated": True,
        "read_only": False,
        "user": {key: user[key] for key in ("id", "email", "locale")},
        "expires_at": session.expires_at,
    }


@router.get("/me")
def me(request: Request) -> dict[str, Any]:
    require_user(request)
    return session_state(request)


@router.get("/auth/demo", response_model=DemoWorkspace)
def demo(request: Request) -> DemoWorkspace:
    auth = service(request)
    with auth.engine.connect() as db:
        datasets = Repositories(db, actor=demo_actor(request)).datasets.list_page()
    return DemoWorkspace(
        datasets=[DemoDataset.model_validate(row) for row in datasets],
        examples=examples(
            auth.engine, auth.settings.demo_owner_id, environment=auth.settings.environment
        ),
    )


class AuthBodyLimitMiddleware:
    """Bound credential JSON even with absent/dishonest Content-Length."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") not in CREDENTIAL_PATHS:
            await self.app(scope, receive, send)
            return
        size = 0

        async def bounded_receive() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > 8192:
                raise HTTPException(413)
            return message

        await self.app(scope, bounded_receive, send)

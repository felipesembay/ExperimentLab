"""API contract, privacy and startup configuration tests (no network or database)."""

import json
from importlib.metadata import version
from uuid import UUID

import pytest
import structlog
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from experimentlab_api.main import create_app
from experimentlab_api.settings import Settings


def test_health_version_and_openapi() -> None:
    app = create_app(Settings(git_sha="a" * 40))
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.json() == {"status": "ok"}
        UUID(health.headers["x-request-id"])
        assert client.get("/api/v1/version").json() == {
            "api_version": version("experimentlab-api"),
            "engine_version": version("experimentlab"),
            "git_sha": "a" * 40,
        }
        schema = client.get("/api/v1/openapi.json").json()
        assert schema["info"]["version"] == version("experimentlab-api")
        assert "/api/v1/health" in schema["paths"]
        errors = schema["paths"]["/api/v1/health"]["get"]["responses"]
        assert "application/problem+json" in errors["500"]["content"]
        assert client.get("/api/v1/docs").status_code == 200


def test_unknown_git_sha_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EXPERIMENTLAB_GIT_SHA", raising=False)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/version").json()["git_sha"] is None


def test_settings_from_env_and_invalid_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXPERIMENTLAB_ENV", "demo")
    monkeypatch.setenv("EXPERIMENTLAB_LOG_LEVEL", "WARNING")
    assert Settings().env == "demo"
    assert Settings().log_level == "WARNING"
    for field, value in [("env", "production"), ("log_level", "invalid"), ("git_sha", "bad")]:
        with pytest.raises(ValidationError):
            Settings(**{field: value})


class Input(BaseModel):
    count: int


@pytest.mark.parametrize(
    ("method", "path", "payload", "status"),
    [
        ("GET", "/private-secret?token=secret", None, 404),
        ("POST", "/api/v1/health", None, 405),
        ("POST", "/validate", {"count": "secret"}, 422),
        ("GET", "/explode", None, 500),
        ("GET", "/denied", None, 401),
    ],
)
def test_problem_contract_and_no_secrets(
    method: str,
    path: str,
    payload: dict[str, str] | None,
    status: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(Settings(log_level="INFO"))

    @app.post("/validate")
    async def validate(data: Input) -> Input:
        return data

    @app.get("/explode")
    async def explode() -> None:
        raise RuntimeError("secret database credentials")

    @app.get("/denied")
    async def denied() -> None:
        raise HTTPException(401, "secret", headers={"WWW-Authenticate": "Bearer"})

    with TestClient(app) as client:
        response = client.request(method, path, json=payload, headers={"X-Request-ID": "secret"})
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    problem = response.json()
    assert problem["type"] == "about:blank"
    assert problem["status"] == status
    request_id = response.headers["x-request-id"]
    UUID(request_id)
    assert problem["request_id"] == request_id
    assert problem["instance"] == f"urn:uuid:{request_id}"
    if status == 401:
        assert response.headers["www-authenticate"] == "Bearer"
    assert "secret" not in response.text
    logs = capsys.readouterr().out
    assert "secret" not in logs
    events = [json.loads(line) for line in logs.splitlines()]
    assert events[-1]["status"] == status
    assert events[-1]["request_id"] == request_id
    assert "request_id" not in structlog.contextvars.get_contextvars()


def test_logging_allowlist_and_distinct_request_ids(capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(create_app(Settings(log_level="INFO"))) as client:
        first = client.get("/api/v1/health")
        second = client.get("/api/v1/health")
        structlog.get_logger().info(
            "privacy_check", email="secret", token="secret", data=["secret"]
        )
    assert first.headers["x-request-id"] != second.headers["x-request-id"]
    logs = capsys.readouterr().out
    assert "secret" not in logs
    event = json.loads(logs.splitlines()[-1])
    assert event["event"] == "privacy_check"

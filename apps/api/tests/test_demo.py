"""Public demo transport/admission are separate from statistical computation."""

import runpy
from pathlib import Path

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from experimentlab_api.auth.service import AuthError
from experimentlab_api.demo import admission, analysis_workload, simulation_workload, transport
from experimentlab_api.main import create_app
from experimentlab_api.settings import Settings

KEY = "synthetic-proxy-secret-" * 3


def request(path: str = "/api/v1/auth/session", method: str = "GET", **headers: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "scheme": "http",
            "query_string": b"",
            "server": ("synthetic", 80),
            "client": ("192.0.2.1", 1234),
            "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
        }
    )


def test_demo_proxy_is_required_and_client_identity_cannot_be_forged() -> None:
    for config, item, expected in [
        (Settings(env="demo"), request(), 503),
        (Settings(env="demo", proxy_secret=KEY), request(), 403),
        (
            Settings(env="demo", proxy_secret=KEY),
            request(
                **{
                    "x-experimentlab-proxy-key": KEY,
                    "x-experimentlab-client-ip": "203.0.113.1, evil",
                }
            ),
            403,
        ),
    ]:
        with pytest.raises(AuthError) as error:
            transport(item, config)
        assert error.value.status == expected
    item = request(**{"x-experimentlab-proxy-key": KEY, "x-experimentlab-client-ip": "203.0.113.2"})
    transport(item, Settings(env="demo", proxy_secret=KEY))
    assert item.client.host == "203.0.113.2"
    assert item.scope["scheme"] == "https"
    local = request(**{"x-experimentlab-client-ip": "203.0.113.99"})
    transport(local, Settings())
    assert local.client.host == "192.0.2.1"


def test_public_demo_metadata_and_direct_backend_denial() -> None:
    with TestClient(create_app(Settings(env="demo", proxy_secret=KEY))) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/deployment").status_code == 403
        response = client.get(
            "/api/v1/deployment",
            headers={"X-ExperimentLab-Proxy-Key": KEY, "X-ExperimentLab-Client-IP": "203.0.113.1"},
        )
        assert response.status_code == 200
        assert response.json() == {
            "environment": "demo",
            "registration_enabled": False,
            "uploads_enabled": False,
            "jobs_per_24h": 20,
            "max_pending_jobs": 2,
        }
        assert KEY not in response.text


@pytest.mark.parametrize("path", ["/api/v1/auth/register", "/api/v1/datasets/uploads"])
def test_demo_closes_public_growth_endpoints(path: str) -> None:
    with pytest.raises(AuthError) as error:
        admission(request(path, "POST"), Settings(env="demo"))
    assert error.value.status == 403
    admission(request(path, "POST"), Settings(env="local"))


def test_demo_workload_caps_do_not_change_native_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXPERIMENTLAB_ENV", "demo")
    analysis_workload(100000, [2000])
    simulation_workload(1000, 1000)
    for function, args in [
        (analysis_workload, (100001, [])),
        (analysis_workload, (100, [2001])),
        (simulation_workload, (1001, 30)),
        (simulation_workload, (1000, 1001)),
    ]:
        with pytest.raises(AuthError) as error:
            function(*args)
        assert error.value.status == 413
    monkeypatch.setenv("EXPERIMENTLAB_ENV", "local")
    analysis_workload(200000, [20000])
    simulation_workload(20000, 200)


def test_public_container_configuration_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    validate = runpy.run_path(str(Path(__file__).resolve().parents[3] / "deploy/serve.py"))[
        "validate"
    ]
    values = {
        "EXPERIMENTLAB_ENV": "demo",
        "EXPERIMENTLAB_PROXY_SECRET": KEY,
        "SESSION_SECRET": KEY,
        "SESSION_COOKIE_SECURE": "true",
        "CORS_ALLOWED_ORIGINS": "https://synthetic.example.com",
        "DATABASE_URL": "postgresql+psycopg://runtime:synthetic@db.invalid/example?sslmode=verify-full",
        "S3_BUCKET": "synthetic-private-bucket",
        "S3_ENDPOINT_URL": "https://synthetic-storage.example.com",
        "S3_ACCESS_KEY_ID": "synthetic-key-id",
        "S3_SECRET_ACCESS_KEY": "synthetic-secret-key",
        "EXPERIMENTLAB_GIT_SHA": "a" * 40,
        "EXPERIMENTLAB_LOCK_PATH": str(Path("uv.lock").resolve()),
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    validate()
    for key, value in [
        ("SESSION_COOKIE_SECURE", "false"),
        ("CORS_ALLOWED_ORIGINS", "http://synthetic.example.com"),
        (
            "DATABASE_URL",
            "postgresql+psycopg://runtime:synthetic@db.invalid/example?sslmode=require",
        ),
        ("S3_BUCKET", ""),
        ("S3_ENDPOINT_URL", "http://synthetic-storage.example.com"),
        ("S3_ACCESS_KEY_ID", ""),
        ("EXPERIMENTLAB_GIT_SHA", ""),
        ("EXPERIMENTLAB_WORKER_PER_OWNER_LIMIT", "2"),
    ]:
        with monkeypatch.context() as patch:
            patch.setenv(key, value)
            with pytest.raises(
                ValueError, match=r"validation|Public|HTTPS|TLS|durable|provenance|concurrency"
            ):
                validate()

"""Synthetic public-demo guards with real PostgreSQL admission transactions."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from test_analysis_jobs import ORIGIN
from test_analysis_jobs import auth as auth
from test_analysis_jobs import auth_database as auth_database
from test_analysis_jobs import scenario as scenario
from test_auth import account

from experimentlab_api.auth.service import AuthError, AuthService
from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.db import schema as s
from experimentlab_api.jobs import PostgresJobQueue
from experimentlab_api.main import create_app
from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.settings import Settings

KEY = "synthetic-proxy-secret-" * 3
PROXY = {"X-ExperimentLab-Proxy-Key": KEY, "X-ExperimentLab-Client-IP": "203.0.113.10"}


def test_global_pending_limit_is_atomic_across_owners(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    with TestClient(scenario["app"], base_url=ORIGIN) as other:
        account(other)
        second = Actor(UUID(other.get("/api/v1/me").json()["user"]["id"]))
        monkeypatch.setenv("EXPERIMENTLAB_ENV", "demo")
        monkeypatch.setenv("EXPERIMENTLAB_DEMO_MAX_PENDING_JOBS", "1")

        def enqueue(actor: Actor) -> int:
            try:
                with scenario["engine"].begin() as db:
                    PostgresJobQueue().enqueue(db, actor=actor, kind="system.ping", payload={})
                return 202
            except AuthError as error:
                return error.status

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                assert sorted(pool.map(enqueue, [scenario["actor"], second])) == [202, 429]
        finally:
            with scenario["engine"].begin() as db:
                Repositories(db, actor=second).users.delete(second.user_id)


def test_rolling_daily_limit_counts_completed_jobs(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EXPERIMENTLAB_ENV", "demo")
    monkeypatch.setenv("EXPERIMENTLAB_DEMO_JOBS_PER_24H", "2")
    queue = PostgresJobQueue()
    for _ in range(2):
        with scenario["engine"].begin() as db:
            queue.enqueue(db, actor=scenario["actor"], kind="system.ping", payload={})
        with scenario["engine"].begin() as db:
            claim = queue.claim(db)
            assert queue.complete(db, claim, {"status": "ok"})
    with pytest.raises(AuthError) as error, scenario["engine"].begin() as db:
        queue.enqueue(db, actor=scenario["actor"], kind="system.ping", payload={})
    assert error.value.status == 429
    with scenario["engine"].begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.owner_id == scenario["actor"].user_id)
            .values(created_at=sa.func.now() - timedelta(hours=25))
        )
        assert (
            queue.enqueue(db, actor=scenario["actor"], kind="system.ping", payload={})["status"]
            == "queued"
        )


def test_public_forwarding_preserves_secure_cookie_csrf_and_closes_growth(scenario: dict) -> None:
    original = scenario["app"].state.auth_service
    service = AuthService(
        scenario["engine"],
        AuthSettings(secret=original.settings.secret, environment="demo", cookie_secure=True),
    )
    app = create_app(
        Settings(env="demo", proxy_secret=KEY, cors_allowed_origins=(ORIGIN,)), auth=service
    )
    with TestClient(app, base_url=ORIGIN) as client:
        old_cookie = scenario["client"].cookies.get(original.settings.cookie_name)
        client.cookies.set(
            service.settings.cookie_name, old_cookie, domain="synthetic.example.com", path="/"
        )
        assert client.get("/api/v1/me").status_code == 403
        assert client.get("/api/v1/me", headers=PROXY).status_code == 200
        csrf = client.get("/api/v1/auth/csrf", headers=PROXY)
        assert "Secure" in csrf.headers["set-cookie"]
        assert "HttpOnly" in csrf.headers["set-cookie"]
        assert client.post("/api/v1/auth/logout", headers=PROXY).status_code == 403
        headers = {**PROXY, "Origin": ORIGIN, "X-CSRF-Token": csrf.json()["csrf_token"]}
        assert client.post("/api/v1/auth/register", json={}, headers=headers).status_code == 403
        assert (
            client.post(
                "/api/v1/datasets/uploads", content=b"synthetic body", headers=headers
            ).status_code
            == 403
        )

"""Real PostgreSQL/HTTP/worker simulations with fencing and atomic publication."""

import copy
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from test_analysis_jobs import ORIGIN
from test_analysis_jobs import auth as auth
from test_analysis_jobs import auth_database as auth_database
from test_analysis_jobs import scenario as scenario
from test_auth import account

from experimentlab_api.db import schema as s
from experimentlab_api.jobs import PostgresJobQueue
from experimentlab_api.jobs.errors import InvalidJobResultError
from experimentlab_api.repositories import Repositories
from experimentlab_api.simulations.service import SimulationService, simulation_run
from experimentlab_api.worker import Worker


def enqueue(state: dict, **params: object):
    return state["client"].post(
        "/api/v1/simulations",
        headers=state["headers"],
        json={
            "scenario": "binary",
            "replications": 100,
            "seed": 42,
            **params,
        },
    )


def test_worker_round_trip_and_owner_scope(scenario: dict) -> None:
    c = scenario["client"]
    created = enqueue(scenario)
    assert created.status_code == 202, created.text
    identifier = created.json()["id"]
    assert created.json()["result"] is None
    assert Worker(scenario["engine"], {"simulation.run": simulation_run}).run_once()
    result = c.get(f"/api/v1/simulations/{identifier}").json()
    assert result["status"] == "succeeded", result
    assert result["result"]["result"]["seed"] == 42
    assert result["result"]["classification"] == "synthetic"
    assert result["confirmatory"] is False
    assert "lease_token" not in result
    with scenario["engine"].connect() as db:
        rows = Repositories(db, actor=scenario["actor"]).audit.list_page(
            filters={"entity_id": UUID(identifier)}
        )
        assert {r["action"] for r in rows} == {"simulation_queued", "simulation_completed"}
    with TestClient(scenario["app"], base_url=ORIGIN) as other:
        assert other.get(f"/api/v1/simulations/{identifier}").status_code == 401
        assert (
            other.post("/api/v1/simulations", headers={"Origin": ORIGIN}, json={}).status_code
            == 401
        )
        account(other)
        for key in [identifier, str(uuid4())]:
            assert other.get(f"/api/v1/simulations/{key}").status_code == 404


def test_body_csrf_bounds_capacity_and_build(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = scenario["client"]
    assert (
        c.post(
            "/api/v1/simulations", headers={"Origin": ORIGIN}, json={"scenario": "binary"}
        ).status_code
        == 403
    )
    assert (
        c.post(
            "/api/v1/simulations",
            headers={**scenario["headers"], "Content-Type": "application/json"},
            content=iter([b" " * 16385]),
        ).status_code
        == 413
    )
    assert enqueue(scenario, n_control=29).status_code == 422
    assert enqueue(scenario, owner_id=str(uuid4())).status_code == 422
    monkeypatch.setenv("EXPERIMENTLAB_LOCK_PATH", "/tmp/synthetic-nonexistent-simulation-lock")
    assert enqueue(scenario).status_code == 503
    from pathlib import Path

    monkeypatch.setenv("EXPERIMENTLAB_LOCK_PATH", str(Path("uv.lock").resolve()))
    for _ in range(8):
        assert enqueue(scenario).status_code == 202
    assert enqueue(scenario).status_code == 429
    assert SimulationService(scenario["engine"], None).git_sha is None


def test_build_drift_is_permanent(scenario: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    created = enqueue(scenario)
    monkeypatch.setenv("EXPERIMENTLAB_GIT_SHA", "b" * 40)
    assert Worker(scenario["engine"], {"simulation.run": simulation_run}).run_once()
    row = scenario["client"].get(f"/api/v1/simulations/{created.json()['id']}").json()
    assert row["status"] == "failed"
    assert row["error_code"] == "invalid_payload"
    assert row["result"] is None


def test_forged_output_stale_lease_and_atomic_audit(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    from experimentlab_api.repositories.scoped import AuditRepository

    created = enqueue(scenario)
    q = PostgresJobQueue()
    with scenario["engine"].begin() as db:
        claim = q.claim(db)
    output = simulation_run(claim)
    for field, value in [
        ("seed", 43),
        ("replications", 101),
        ("synthetic", False),
        ("scenario", "forged"),
    ]:
        bad = copy.deepcopy(output)
        bad["result"][field] = value
        with (
            scenario["engine"].begin() as db,
            pytest.raises(InvalidJobResultError),
            db.begin_nested(),
        ):
            q.complete(db, claim, bad)
    for index, field, value in [
        (0, "estimate", 2),
        (0, "mc_standard_error", -1),
        (3, "estimate", -1),
        (1, "lower_band", 2),
    ]:
        bad = copy.deepcopy(output)
        bad["result"]["estimates"][index][field] = value
        with (
            scenario["engine"].begin() as db,
            pytest.raises(InvalidJobResultError),
            db.begin_nested(),
        ):
            q.complete(db, claim, bad)
    original = AuditRepository.create

    def fail(*args: object, **kwargs: object):
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(AuditRepository, "create", fail)
    with (
        pytest.raises(RuntimeError, match="synthetic audit failure"),
        scenario["engine"].begin() as db,
    ):
        q.complete(db, claim, output)
    row = scenario["client"].get(f"/api/v1/simulations/{created.json()['id']}").json()
    assert row["status"] == "running"
    assert row["result"] is None
    monkeypatch.setattr(AuditRepository, "create", original)
    with scenario["engine"].begin() as db:
        assert q.complete(db, claim, output)
        assert q.complete(db, claim, output) is False
    enqueue(scenario)
    with scenario["engine"].begin() as db:
        old = q.claim(db)
    output = simulation_run(old)
    with scenario["engine"].begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == old.id)
            .values(lease_expires_at=sa.func.now() - timedelta(seconds=1))
        )
        assert q.recover(db) == 1
        assert q.complete(db, old, output) is False

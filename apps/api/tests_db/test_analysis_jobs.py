"""Synthetic HTTP -> durable PostgreSQL -> spawned worker -> fenced publication."""

import copy
import io
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import numpy as np
import pandas as pd
import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError
from test_auth import account
from test_auth import auth as auth
from test_auth import auth_database as auth_database

from experimentlab.contracts import ExperimentPlan
from experimentlab_api.datasets.models import UploadMetadata, UploadSettings
from experimentlab_api.datasets.service import DatasetService
from experimentlab_api.db import schema as s
from experimentlab_api.jobs import PostgresJobQueue
from experimentlab_api.jobs.errors import InvalidJobResultError
from experimentlab_api.main import create_app
from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.handler import analysis_run
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import RunService
from experimentlab_api.settings import Settings
from experimentlab_api.storage import LocalObjectStorage
from experimentlab_api.worker import Worker

ORIGIN = "https://synthetic.example.com"
BUILD = "a" * 40  # Explicit synthetic build identity; actual source/lock hashes are computed.


@pytest.fixture
def scenario(auth: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict]:
    monkeypatch.setenv(
        "DATABASE_URL",
        auth.engine.url.update_query_dict(
            {"options": "-c role=experimentlab_app"}
        ).render_as_string(hide_password=False),
    )
    monkeypatch.setenv("EXPERIMENTLAB_GIT_SHA", BUILD)
    monkeypatch.setenv("EXPERIMENTLAB_LOCK_PATH", str(Path("uv.lock").resolve()))
    monkeypatch.setenv("EXPERIMENTLAB_OBJECT_DIR", str(tmp_path / "objects"))
    storage = LocalObjectStorage(tmp_path / "objects")
    app = create_app(
        Settings(cors_allowed_origins=(ORIGIN,), git_sha=BUILD), auth=auth, storage=storage
    )
    with TestClient(app, base_url=ORIGIN) as c:
        _, headers = account(c)
        owner = UUID(c.get("/api/v1/me").json()["user"]["id"])
        state = {
            "client": c,
            "headers": headers,
            "engine": auth.engine,
            "storage": storage,
            "actor": Actor(owner),
            "app": app,
        }
        yield state
        with auth.engine.begin() as db:
            Repositories(db, actor=Actor(owner)).users.delete(owner)


def seed(
    state: dict,
    method: str = "two_proportion_ztest",
    *,
    issue: str | None = None,
    locked: bool = True,
    arms: int = 2,
) -> dict:
    plan = ExperimentPlan.model_validate(
        {
            "name": "synthetic job plan",
            "hypothesis_null": "No difference",
            "hypothesis_alternative": "Difference",
            "arms": [
                {
                    "key": "control" if i == 0 else f"treatment{i}",
                    "name": str(i),
                    "is_control": i == 0,
                    "allocation": 1 / arms,
                }
                for i in range(arms)
            ],
            "randomization_unit": "user",
            "analysis_unit": "user",
            "primary_metric": {
                "key": "outcome",
                "name": "Synthetic outcome",
                "type": "binary",
                "column": "outcome",
            },
            "mde": {"type": "absolute", "value": 0.02},
            "analysis_method": method,
        }
    )
    template = {
        "params": {
            "plan": plan.model_dump(mode="json"),
            "mapping": {
                "user_id": "id",
                "treatment": "arm",
                "outcomes": ["outcome"],
                "treatment_labels": {str(i): a.key for i, a in enumerate(plan.arms)},
            },
        }
    }
    data = pd.DataFrame(
        {
            "id": np.arange(100 * arms),
            "arm": np.repeat(np.arange(arms), 100),
            "outcome": np.concatenate(
                [np.r_[np.ones(20 + 10 * i), np.zeros(80 - 10 * i)] for i in range(arms)]
            ),
        }
    )
    if issue == "multi_assignment":
        data.loc[100:110, "id"] = data.loc[:10, "id"].to_numpy()
    content = io.BytesIO(data.to_csv(index=False).encode())
    dataset = DatasetService(state["engine"], state["storage"], UploadSettings()).upload(
        state["actor"],
        content,
        "synthetic.csv",
        "text/csv",
        UploadMetadata(name="synthetic worker input", classification="synthetic"),
    )
    with state["engine"].begin() as db:
        r = Repositories(db, actor=state["actor"])
        experiment = r.experiments.create({"name": "synthetic worker experiment"})
        plan = r.plan_versions.create(
            {"experiment_id": experiment["id"], "version": 1, "plan": template["params"]["plan"]}
        )
        if locked:
            r.plan_versions.update(
                plan["id"],
                {
                    "content_hash": digest(template["params"]["plan"]),
                    "locked_at": datetime.now(UTC),
                },
            )
        mapping = r.column_mappings.create(
            {
                "dataset_version_id": dataset["version"]["id"],
                "mapping": template["params"]["mapping"],
            }
        )
    return {
        "experiment": str(experiment["id"]),
        "plan_version_id": str(plan["id"]),
        "dataset_version_id": str(dataset["version"]["id"]),
        "mapping_id": str(mapping["id"]),
    }


def enqueue(state: dict, parent: dict, **options: Any) -> Any:
    return state["client"].post(
        f"/api/v1/experiments/{parent['experiment']}/runs",
        headers=state["headers"],
        json={
            "run_type": "frequentist",
            **{k: v for k, v in parent.items() if k != "experiment"},
            **options,
        },
    )


def work(state: dict) -> None:
    assert Worker(state["engine"], {"analysis.run": analysis_run}).run_once()


def test_http_worker_atomic_success_and_provenance(scenario: dict) -> None:
    parents = seed(scenario)
    created = enqueue(scenario, parents)
    assert created.status_code == 202, created.text
    assert created.json()["status"] == "queued"
    work(scenario)
    final = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}")
    assert final.status_code == 200
    row = final.json()
    assert row["status"] == "succeeded", row
    assert row["confirmatory"] is True
    assert row["result"]["quality"]["overall_status"] == "valid"
    assert row["result"]["comparisons"][0]["result"]["p_value"] is not None
    provenance = row["result"]["provenance"]
    assert provenance["git_sha"] == BUILD
    assert len(provenance["lock_hash"]) == 64
    assert len(provenance["source_sha256"]) == 64
    assert provenance["classification"] == "synthetic"
    with scenario["engine"].connect() as db:
        assert (
            db.execute(
                sa.select(s.jobs.c.status).where(s.jobs.c.id == UUID(row["job_id"]))
            ).scalar_one()
            == "succeeded"
        )
        assert (
            db.execute(
                sa.select(sa.func.count())
                .select_from(s.quality_reports)
                .where(s.quality_reports.c.run_id == UUID(row["id"]))
            ).scalar_one()
            == 1
        )
        actions = (
            db.execute(
                sa.select(s.audit_log.c.action).where(s.audit_log.c.entity_id == UUID(row["id"]))
            )
            .scalars()
            .all()
        )
        assert set(actions) == {"queued", "completed"}


def test_invalid_quality_blocks_confirmation_and_ship(scenario: dict) -> None:
    parents = seed(scenario, issue="multi_assignment")
    created = enqueue(scenario, parents)
    assert created.status_code == 202
    work(scenario)
    row = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}").json()
    assert row["status"] == "succeeded", row
    assert row["confirmatory"] is False
    assert row["result"]["quality"]["overall_status"] == "invalid"
    assert row["result"]["comparisons"][0]["result"] is not None
    with scenario["engine"].begin() as db:
        with pytest.raises(DBAPIError, match="Unsafe ship"), db.begin_nested():
            Repositories(db, actor=scenario["actor"]).decisions.create(
                {
                    "experiment_id": UUID(parents["experiment"]),
                    "run_id": UUID(row["id"]),
                    "decision": "ship",
                    "rationale": "synthetic must fail",
                }
            )
        with pytest.raises(DBAPIError), db.begin_nested():
            Repositories(db, actor=scenario["actor"]).runs.update(
                UUID(row["id"]), {"confirmatory": True}
            )


def test_quality_job_and_actual_cli_registry(scenario: dict) -> None:
    parents = seed(scenario)
    created = enqueue(scenario, parents, run_type="quality")
    assert created.status_code == 202
    result = subprocess.run(
        [".venv/bin/python", "-m", "experimentlab_api.worker", "--once"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    row = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}").json()
    assert row["status"] == "succeeded", row
    assert row["confirmatory"] is False
    assert row["result"]["comparisons"] == []
    assert "quality_only" in row["result"]["not_confirmatory_reasons"]
    assert "outcome" not in result.stdout


def test_foreign_and_missing_ids_and_anonymous_are_denied(scenario: dict) -> None:
    parents = seed(scenario)
    created = enqueue(scenario, parents)
    with TestClient(scenario["app"], base_url=ORIGIN) as other:
        assert (
            other.post(
                f"/api/v1/experiments/{parents['experiment']}/runs",
                headers={"Origin": ORIGIN},
                json={},
            ).status_code
            == 401
        )
        _, headers = account(other)
        for identifier in [created.json()["id"], str(uuid4())]:
            assert other.get(f"/api/v1/runs/{identifier}").status_code == 404
        for identifier in [parents["experiment"], str(uuid4())]:
            assert (
                other.post(
                    f"/api/v1/experiments/{identifier}/runs",
                    headers=headers,
                    json={
                        "run_type": "quality",
                        **{k: v for k, v in parents.items() if k != "experiment"},
                    },
                ).status_code
                == 404
            )
    for field in ("dataset_version_id", "mapping_id", "plan_version_id"):
        bad = enqueue(scenario, {**parents, field: str(uuid4())})
        assert bad.status_code == 404


def test_input_build_mismatch_is_permanent_and_never_publishes(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    parents = seed(scenario)
    created = enqueue(scenario, parents)
    assert created.status_code == 202
    monkeypatch.setenv("EXPERIMENTLAB_GIT_SHA", "b" * 40)
    work(scenario)
    row = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}").json()
    assert row["status"] == "failed"
    assert row["error_code"] == "invalid_payload"
    assert row["result"] is None
    assert row["confirmatory"] is False


def test_fencing_rejects_forged_confirmation_and_incomplete_families(scenario: dict) -> None:
    parents = seed(scenario, locked=False)
    created = enqueue(scenario, parents)
    queue = PostgresJobQueue()
    with scenario["engine"].begin() as db:
        claim = queue.claim(db)
    valid = analysis_run(claim)
    for forged in ({**valid, "confirmatory": True}, {**valid, "comparisons": []}):
        with (
            scenario["engine"].begin() as db,
            pytest.raises(InvalidJobResultError),
            db.begin_nested(),
        ):
            queue.complete(db, claim, forged)
    with scenario["engine"].begin() as db:
        assert queue.complete(db, claim, valid)
    final = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}").json()
    assert final["status"] == "succeeded"
    assert final["confirmatory"] is False
    with scenario["engine"].begin() as db:
        assert queue.complete(db, claim, valid) is False


def test_capacity_body_limit_configuration_and_snapshots(scenario: dict) -> None:
    parents = seed(scenario)
    assert RunService(scenario["engine"], None).git_sha is None
    c = scenario["client"]
    response = c.post(
        f"/api/v1/experiments/{parents['experiment']}/runs",
        headers={**scenario["headers"], "Content-Type": "application/json"},
        content=iter([b" " * 16385]),
    )
    assert response.status_code == 413
    for _ in range(8):
        assert enqueue(scenario, parents).status_code == 202
    limited = enqueue(scenario, parents)
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"
    with scenario["engine"].connect() as db:
        rows = Repositories(db, actor=scenario["actor"]).runs.list_page()
        for row in rows:
            params = row["params"]
            assert digest(params["plan"]) == params["plan_hash"]
            assert (
                digest({k: v for k, v in params.items() if k != "input_hash"})
                == params["input_hash"]
            )


def test_mismatched_parent_and_invalid_method_leave_no_orphan(scenario: dict) -> None:
    first = seed(scenario)
    second = seed(scenario)
    assert enqueue(scenario, {**first, "mapping_id": second["mapping_id"]}).status_code == 404
    assert (
        enqueue(
            scenario, first, analyses=[{"metric_key": "outcome", "method": "welch_t"}]
        ).status_code
        == 422
    )
    assert (
        enqueue(
            scenario, first, analyses=[{"metric_key": "unknown", "method": "two_proportion_ztest"}]
        ).status_code
        == 422
    )
    assert enqueue(scenario, first, owner_id=str(uuid4())).status_code == 422
    with scenario["engine"].connect() as db:
        r = Repositories(db, actor=scenario["actor"])
        assert r.jobs.count_pending() == 0
        assert r.runs.list_page() == []


@pytest.mark.parametrize(
    ("method", "arms"),
    [
        ("two_proportion_ztest", 3),
        ("chi_square", 3),
        ("fisher_exact", 2),
        ("logistic_regression", 2),
    ],
)
def test_fenced_publication_checks_multi_arm_and_method_identity(
    scenario: dict, method: str, arms: int
) -> None:
    parents = seed(scenario, method, arms=arms)
    created = enqueue(scenario, parents)
    assert created.status_code == 202
    queue = PostgresJobQueue()
    with scenario["engine"].begin() as db:
        claim = queue.claim(db)
    result = analysis_run(claim)
    if arms > 2:
        bad = copy.deepcopy(result)
        bad["families"] = {}
        with (
            scenario["engine"].begin() as db,
            pytest.raises(InvalidJobResultError),
            db.begin_nested(),
        ):
            queue.complete(db, claim, bad)
    with scenario["engine"].begin() as db:
        assert queue.complete(db, claim, result)
    row = scenario["client"].get(f"/api/v1/runs/{created.json()['id']}").json()
    assert row["status"] == "succeeded"


def test_publication_audit_failure_rolls_back_all_output(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    from experimentlab_api.repositories.scoped import AuditRepository

    parents = seed(scenario)
    created = enqueue(scenario, parents)
    queue = PostgresJobQueue()
    with scenario["engine"].begin() as db:
        claim = queue.claim(db)
    result = analysis_run(claim)
    original = AuditRepository.create

    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(AuditRepository, "create", fail)
    with (
        pytest.raises(RuntimeError, match="synthetic audit failure"),
        scenario["engine"].begin() as db,
    ):
        queue.complete(db, claim, result)
    with scenario["engine"].connect() as db:
        r = Repositories(db, actor=scenario["actor"])
        row = r.runs.get(UUID(created.json()["id"]))
        assert row["status"] == "running"
        assert row["result"] is None
        assert r.quality_reports.list_page(filters={"run_id": row["id"]}) == []
    monkeypatch.setattr(AuditRepository, "create", original)
    with scenario["engine"].begin() as db:
        assert queue.complete(db, claim, result)


def test_old_attempt_cannot_publish_reports_after_recovery(scenario: dict) -> None:
    parents = seed(scenario)
    created = enqueue(scenario, parents)
    queue = PostgresJobQueue(retry_base_seconds=0)
    with scenario["engine"].begin() as db:
        old = queue.claim(db)
    result = analysis_run(old)
    with scenario["engine"].begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == old.id)
            .values(lease_expires_at=sa.func.now() - timedelta(seconds=1))
        )
        assert queue.recover(db) == 1
        new = queue.claim(db)
        assert queue.complete(db, old, result) is False
    fresh = analysis_run(new)
    with scenario["engine"].begin() as db:
        assert queue.complete(db, new, fresh)
        assert (
            len(
                Repositories(db, actor=scenario["actor"]).quality_reports.list_page(
                    filters={"run_id": UUID(created.json()["id"])}
                )
            )
            == 1
        )


def test_draft_plan_changes_do_not_rewrite_queued_snapshot(scenario: dict) -> None:
    parents = seed(scenario, locked=False)
    enqueue(scenario, parents)
    with scenario["engine"].begin() as db:
        r = Repositories(db, actor=scenario["actor"])
        row = r.plan_versions.get(UUID(parents["plan_version_id"]))
        changed = {**row["plan"], "analysis_method": "fisher_exact"}
        r.plan_versions.update(row["id"], {"plan": changed})
        claim = PostgresJobQueue().claim(db)
    output = analysis_run(claim)
    assert output["comparisons"][0]["result"]["method"]["id"] == "two_proportion_ztest"
    assert output["confirmatory"] is False
    with scenario["engine"].begin() as db:
        assert PostgresJobQueue().complete(db, claim, output)


def test_missing_build_manifest_and_csrf_fail_closed(
    scenario: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    parents = seed(scenario)
    c = scenario["client"]
    payload = {"run_type": "quality", **{k: v for k, v in parents.items() if k != "experiment"}}
    path = f"/api/v1/experiments/{parents['experiment']}/runs"
    assert c.post(path, json=payload, headers={"Origin": ORIGIN}).status_code == 403
    monkeypatch.setenv("EXPERIMENTLAB_LOCK_PATH", "/tmp/synthetic-nonexistent-build-lock")
    assert c.post(path, json=payload, headers=scenario["headers"]).status_code == 503
    assert c.get("/api/v1/health").status_code == 200


def test_populated_confirmation_upgrade_and_reversible_safety() -> None:
    from alembic import command
    from conftest import migration_config, temporary_database
    from test_migrations import sample_graph

    with temporary_database() as engine, engine.begin() as db:
        config = migration_config(db)
        command.upgrade(config, "0004")
        graph = sample_graph(db)
        run = db.execute(
            s.analysis_runs.insert()
            .values(**graph, confirmatory=True)
            .returning(s.analysis_runs.c.id)
        ).scalar_one()
        command.upgrade(config, "0005")
        assert (
            db.execute(
                sa.select(s.analysis_runs.c.confirmatory).where(s.analysis_runs.c.id == run)
            ).scalar_one()
            is False
        )
        with pytest.raises(DBAPIError), db.begin_nested():
            db.execute(
                s.analysis_runs.update()
                .where(s.analysis_runs.c.id == run)
                .values(confirmatory=True)
            )
        command.downgrade(config, "0004")
        db.execute(
            s.analysis_runs.update().where(s.analysis_runs.c.id == run).values(confirmatory=True)
        )
        command.upgrade(config, "0005")
        assert (
            db.execute(
                sa.select(s.analysis_runs.c.confirmatory).where(s.analysis_runs.c.id == run)
            ).scalar_one()
            is False
        )

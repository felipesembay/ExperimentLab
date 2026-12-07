"""Public fixtures are synthetic; actual CC0 source rows are never committed."""

from dataclasses import replace
from pathlib import Path

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from test_analysis_jobs import auth as auth
from test_analysis_jobs import auth_database as auth_database
from test_analysis_jobs import scenario as scenario

from experimentlab_api.auth.service import AuthError, AuthService
from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.curation.identity import CURATED_EMAIL, CURATED_OWNER_ID, stable_id
from experimentlab_api.curation.public import examples
from experimentlab_api.curation.seed import artifacts, enqueue_example, reference_artifact, register
from experimentlab_api.db import schema as s
from experimentlab_api.main import create_app
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.runs.handler import analysis_run
from experimentlab_api.settings import Settings
from experimentlab_api.worker import Worker


def test_seed_idempotency_public_mappings_worker_and_private_isolation(scenario: dict) -> None:
    engine, storage = scenario["engine"], scenario["storage"]
    entry = reference_artifact()
    first = register(engine, storage, [entry])
    assert register(engine, storage, [entry]) == first
    with engine.connect() as db:
        public = Repositories(db, actor=Actor(CURATED_OWNER_ID, read_only=True))
        assert public.datasets.get(stable_id(entry.key))["classification"] == "synthetic"
        assert (
            public.column_mappings.get(stable_id(entry.key + "/mapping/1"))["mapping"]
            == entry.mapping
        )
        assert (
            db.execute(
                sa.select(sa.func.count())
                .select_from(s.audit_log)
                .where(s.audit_log.c.action == "curated_seed")
            ).scalar_one()
            == 1
        )
        with pytest.raises(ResourceNotFoundError):
            Repositories(db, actor=Actor(None, read_only=True)).experiments.get(
                stable_id("synthetic-experiment")
            )
    created = enqueue_example(engine, "a" * 40, "frequentist")
    assert enqueue_example(engine, "a" * 40, "frequentist") == created
    worker = Worker(engine, {"analysis.run": analysis_run})
    assert worker.run_once()
    assert enqueue_example(engine, "a" * 40, "frequentist")["status"] == "succeeded"
    result = examples(engine, CURATED_OWNER_ID, environment="demo")
    assert len(result) == 1
    assert result[0].run.classification == "synthetic"
    assert result[0].run.confirmatory is False
    assert result[0].run.result.provenance["classification"] == "synthetic"
    assert examples(engine, scenario["actor"].user_id, environment="demo") == []
    assert examples(engine, CURATED_OWNER_ID, environment="local") == []
    # A configured personal account is never exposed as a saved-example workspace.
    original = scenario["app"].state.auth_service
    service = AuthService(
        engine,
        AuthSettings(
            secret=original.settings.secret, environment="demo", demo_owner_id=CURATED_OWNER_ID
        ),
    )
    cookie, csrf = service.bootstrap(None)
    with pytest.raises(AuthError) as disabled:
        service.login(cookie, csrf, CURATED_EMAIL, "synthetic password that must never log in")
    assert disabled.value.status == 401
    key = "synthetic-proxy-secret-" * 3
    app = create_app(Settings(env="demo", proxy_secret=key), auth=service, storage=storage)
    with TestClient(app) as client:
        headers = {"X-ExperimentLab-Proxy-Key": key, "X-ExperimentLab-Client-IP": "203.0.113.3"}
        reply = client.get("/api/v1/auth/demo", headers=headers)
        assert reply.status_code == 200
        assert len(reply.json()["examples"]) == 1
        assert "password_hash" not in reply.text
        assert "storage_uri" not in reply.text
        assert client.get("/api/v1/runs/" + created["run_id"], headers=headers).status_code == 401
        assert client.get("/api/v1/experiments", headers=headers).status_code == 401
    # Idempotency fails closed when an immutable public record differs.
    with pytest.raises(ValueError, match="differs"):
        register(engine, storage, [replace(entry, name="Synthetic conflicting fixture")])
    with engine.begin() as db:
        Repositories(db, actor=Actor(CURATED_OWNER_ID)).users.delete(CURATED_OWNER_ID)
        db.execute(s.datasets.delete().where(s.datasets.c.id == stable_id(entry.key)))


def test_publication_refuses_unapproved_license_before_reading_rows(tmp_path: Path) -> None:
    import yaml

    root = Path(__file__).resolve().parents[3]
    value = yaml.safe_load((root / "configs/datasets/marketing_ab.yaml").read_text())
    value["license_verified"] = False
    target = tmp_path / "configs/datasets"
    target.mkdir(parents=True)
    (target / "marketing_ab.yaml").write_text(yaml.safe_dump(value))
    with pytest.raises(ValueError, match="not approved"):
        artifacts(tmp_path)


def test_publication_refuses_tampered_source_before_parquet_read(tmp_path: Path) -> None:
    import json

    import yaml

    root = Path(__file__).resolve().parents[3]
    target = tmp_path / "configs/datasets"
    target.mkdir(parents=True)
    manifest = yaml.safe_load((root / "configs/datasets/marketing_ab.yaml").read_text())
    (target / "marketing_ab.yaml").write_text(yaml.safe_dump(manifest))
    (target / "marketing_ab.ingested.json").write_text(
        json.dumps({"bronze": {"sha256": "a" * 64}, "silver": {"sha256": "b" * 64}})
    )
    bronze = tmp_path / "data/bronze/marketing_ab/v1"
    bronze.mkdir(parents=True)
    (bronze / "marketing_AB.csv").write_text("synthetic corrupted checksum fixture\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        artifacts(tmp_path)


def test_bounded_supervisor_finishes_one_claim_without_losing_the_next(scenario: dict) -> None:
    from threading import Event

    from experimentlab_api.jobs import PostgresJobQueue
    from experimentlab_api.worker import system_ping

    queue = PostgresJobQueue()
    for _ in range(2):
        with scenario["engine"].begin() as db:
            queue.enqueue(db, actor=scenario["actor"], kind="system.ping", payload={})
    worker = Worker(scenario["engine"], {"system.ping": system_ping})
    worker.run_forever(Event(), max_jobs=1)
    with scenario["engine"].connect() as db:
        rows = Repositories(db, actor=scenario["actor"]).jobs.list_page()
        assert sorted(row["status"] for row in rows) == ["queued", "succeeded"]
    worker.run_forever(Event(), max_jobs=1)
    with scenario["engine"].connect() as db:
        assert all(
            row["status"] == "succeeded"
            for row in Repositories(db, actor=scenario["actor"]).jobs.list_page()
        )

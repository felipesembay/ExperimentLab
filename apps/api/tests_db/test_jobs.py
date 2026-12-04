"""Real PostgreSQL queue/worker durability, concurrency, fencing and synthetic tasks."""

import contextlib
import json
import multiprocessing as mp
import os
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier, Event
from typing import Any
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from conftest import migration_config, temporary_database
from sqlalchemy.engine import Engine

from experimentlab_api.db import schema as s
from experimentlab_api.jobs import Claim, FailureCode, PostgresJobQueue
from experimentlab_api.logging import configure_logging
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.worker import InvalidJobPayloadError, Worker, WorkerSettings, system_ping


@pytest.fixture(autouse=True)
def worker_logging() -> None:
    # Refresh the sink after pytest replaces/closes its per-test capture streams.
    configure_logging("INFO")


def runtime_engine(url: str) -> Engine:
    engine = sa.create_engine(url, hide_parameters=True)

    @sa.event.listens_for(engine, "connect")
    def restricted(connection: Any, record: Any) -> None:
        with connection.cursor() as cursor:
            cursor.execute("SET ROLE experimentlab_app")
        connection.commit()

    return engine


@pytest.fixture(scope="module")
def job_engine() -> Iterator[Engine]:
    with temporary_database() as admin:
        with admin.begin() as db:
            command.upgrade(migration_config(db), "head")
        engine = runtime_engine(admin.url.render_as_string(hide_password=False))
        try:
            yield engine
        finally:
            engine.dispose()


@pytest.fixture
def actors(job_engine: Engine) -> Iterator[tuple[Actor, Actor]]:
    with job_engine.begin() as db:
        assert db.exec_driver_sql("SELECT current_user").scalar_one() == "experimentlab_app"
        ids = [
            db.execute(
                s.users.insert()
                .values(email=f"synthetic-{uuid4().hex}@example.invalid", password_hash="synthetic")
                .returning(s.users.c.id)
            ).scalar_one()
            for _ in range(2)
        ]
    try:
        yield Actor(ids[0]), Actor(ids[1])
    finally:
        with job_engine.begin() as db:
            db.execute(s.users.delete().where(s.users.c.id.in_(ids)))


def run_data(db: sa.Connection, actor: Actor) -> dict[str, Any]:
    r = Repositories(db, actor=actor)
    experiment = r.experiments.create({"name": "synthetic queue experiment"})
    plan = r.plan_versions.create(
        {"experiment_id": experiment["id"], "version": 1, "plan": {"synthetic": True}}
    )
    dataset = r.datasets.create(
        {"name": "synthetic queue data", "source": "synthetic", "classification": "synthetic"}
    )
    version = r.dataset_versions.create(
        {
            "dataset_id": dataset["id"],
            "version": 1,
            "storage_uri": "synthetic/queue.parquet",
            "sha256": "a" * 64,
            "row_count": 0,
            "schema": {},
        }
    )
    mapping = r.column_mappings.create({"dataset_version_id": version["id"], "mapping": {}})
    return {
        "experiment_id": experiment["id"],
        "plan_version_id": plan["id"],
        "dataset_version_id": version["id"],
        "mapping_id": mapping["id"],
        "run_type": "frequentist",
        "method": "synthetic_fixture",
        "engine_version": "0.1.0",
        "git_sha": "a" * 40,
        "lock_hash": "a" * 64,
    }


def job_row(engine: Engine, identifier: UUID) -> dict[str, Any]:
    with engine.connect() as db:
        return dict(db.execute(sa.select(s.jobs).where(s.jobs.c.id == identifier)).mappings().one())


def linked_run(engine: Engine, identifier: UUID) -> dict[str, Any]:
    with engine.connect() as db:
        return dict(
            db.execute(sa.select(s.analysis_runs).where(s.analysis_runs.c.job_id == identifier))
            .mappings()
            .one()
        )


def synthetic_success(claim: Claim) -> dict[str, Any]:
    return {"synthetic": True, "owner_id": str(claim.owner_id)}


def synthetic_failure(claim: Claim) -> dict[str, Any]:
    print("secret synthetic payload")
    raise RuntimeError("secret synthetic credentials")


def synthetic_invalid_payload(claim: Claim) -> dict[str, Any]:
    raise InvalidJobPayloadError("secret synthetic payload")


def synthetic_invalid_result(claim: Claim) -> dict[str, Any]:
    return {"synthetic": float("nan")}


def synthetic_crash(claim: Claim) -> dict[str, Any]:
    os._exit(7)


def synthetic_slow(claim: Claim) -> dict[str, Any]:
    time.sleep(10)
    return {"synthetic": True}


def synthetic_mark_and_sleep(claim: Claim) -> dict[str, Any]:
    path = Path(claim.payload["synthetic_pid_file"])
    temporary = path.with_suffix(".tmp")
    temporary.write_text(str(os.getpid()))
    temporary.replace(path)
    time.sleep(10)
    return {"synthetic": True}


def running_worker(url: str) -> None:
    engine = runtime_engine(url)
    Worker(
        engine,
        {"synthetic.mark_sleep": synthetic_mark_and_sleep},
        queue=PostgresJobQueue(retry_base_seconds=0),
    ).run_once()


def abandoned_claim(url: str, pipe: Any) -> None:
    engine = runtime_engine(url)
    with engine.begin() as db:
        claim = PostgresJobQueue().claim(db)
    pipe.send(str(claim.id))
    pipe.close()
    os._exit(17)  # Abrupt worker death after commit, without Python/engine cleanup.


def test_committed_job_survives_worker_process_exit_and_restart(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    actor, _ = actors
    queue = PostgresJobQueue(retry_base_seconds=0)
    with job_engine.begin() as db:
        job = queue.enqueue(db, actor=actor, kind="system.ping", payload={})
    parent, child = mp.get_context("spawn").Pipe(duplex=False)
    process = mp.get_context("spawn").Process(
        target=abandoned_claim, args=(job_engine.url.render_as_string(hide_password=False), child)
    )
    process.start()
    child.close()
    try:
        assert parent.poll(10)
        assert parent.recv() == str(job["id"])
        process.join(10)
        assert process.exitcode == 17
    finally:
        if process.is_alive():
            process.kill()
            process.join(5)
        process.close()
        parent.close()
    assert job_row(job_engine, job["id"])["status"] == "running"
    with job_engine.begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(lease_expires_at=sa.func.clock_timestamp() - timedelta(seconds=1))
        )
    worker = Worker(job_engine, {"system.ping": system_ping}, queue=queue)
    assert worker.run_once()
    row = job_row(job_engine, job["id"])
    assert row["status"] == "succeeded"
    assert row["attempts"] == 2


def test_concurrent_claims_respect_owner_limit_and_never_duplicate(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        identifiers = {
            queue.enqueue(db, actor=actor, kind="system.ping", payload={})["id"]
            for actor in actors
            for _ in range(4)
        }
    barrier = Barrier(4)

    def claim_once() -> Claim | None:
        barrier.wait(timeout=5)
        with job_engine.begin() as db:
            return queue.claim(db)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(claim_once) for _ in range(4)]
        claims = [claim for future in futures if (claim := future.result(timeout=10)) is not None]
    assert 1 <= len(claims) <= 2
    assert len({claim.id for claim in claims}) == len(claims)
    assert len({claim.owner_id for claim in claims}) == len(claims)
    seen = {claim.id for claim in claims}
    for claim in claims:
        with job_engine.begin() as db:
            assert queue.complete(db, claim, {"synthetic": True})
    while True:
        with job_engine.begin() as db:
            claim = queue.claim(db)
        if claim is None:
            break
        assert claim.id not in seen
        seen.add(claim.id)
        with job_engine.begin() as db:
            queue.complete(db, claim, {"synthetic": True})
    assert seen == identifiers


def test_locked_job_is_skipped_without_blocking_other_owner(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        first = queue.enqueue(db, actor=actors[0], kind="system.ping", payload={})
        second = queue.enqueue(db, actor=actors[1], kind="system.ping", payload={})
    with job_engine.begin() as locked, ThreadPoolExecutor(max_workers=1) as pool:
        locked.execute(sa.select(s.jobs).where(s.jobs.c.id == first["id"]).with_for_update())

        def claim_other() -> Claim | None:
            with job_engine.begin() as db:
                return queue.claim(db)

        claim = pool.submit(claim_other).result(timeout=5)
        assert claim is not None
        assert claim.id == second["id"]


def test_backoff_and_terminal_attempt_limit_update_run_together(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue(retry_base_seconds=30)
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind="synthetic.fail",
            payload={},
            max_attempts=2,
            run=run_data(db, actors[0]),
        )
    with job_engine.begin() as db:
        first = queue.claim(db)
    with job_engine.begin() as db:
        before_failure = db.execute(sa.select(sa.func.clock_timestamp())).scalar_one()
        assert queue.fail(db, first, FailureCode.HANDLER_FAILED)
    assert job_row(job_engine, job["id"])["run_after"] >= before_failure + timedelta(seconds=30)
    assert linked_run(job_engine, job["id"])["status"] == "queued"
    with job_engine.begin() as db:
        assert queue.claim(db) is None
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(run_after=datetime.now(UTC) - timedelta(seconds=1))
        )
    with job_engine.begin() as db:
        second = queue.claim(db)
    assert second.attempt == 2
    assert second.token != first.token
    with job_engine.begin() as db:
        assert queue.fail(db, second, FailureCode.HANDLER_FAILED)
    assert job_row(job_engine, job["id"])["status"] == "failed"
    assert linked_run(job_engine, job["id"])["status"] == "failed"
    with job_engine.begin() as db:
        assert queue.claim(db) is None


def test_expired_lease_cannot_heartbeat_or_publish_over_new_attempt(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue(retry_base_seconds=0)
    with job_engine.begin() as db:
        job = queue.enqueue(
            db, actor=actors[0], kind="synthetic.success", payload={}, run=run_data(db, actors[0])
        )
    with job_engine.begin() as db:
        old = queue.claim(db)
    before = job_row(job_engine, job["id"])["lease_expires_at"]
    with job_engine.begin() as db:
        assert queue.heartbeat(db, old)
    assert job_row(job_engine, job["id"])["lease_expires_at"] > before
    with job_engine.begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        assert not queue.heartbeat(db, old)
        assert not queue.complete(db, old, {"synthetic": "late"})
        assert queue.recover(db) == 1
    with job_engine.begin() as db:
        current = queue.claim(db)
    with job_engine.begin() as db:
        assert not queue.complete(db, old, {"synthetic": "stale"})
        assert not queue.fail(db, old, FailureCode.HANDLER_FAILED)
        assert queue.complete(db, current, {"synthetic": "current"})
    assert linked_run(job_engine, job["id"])["result"] == {"synthetic": "current"}


def test_timeout_recovery_overrides_fresh_heartbeat(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue(retry_base_seconds=0)
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind="synthetic.slow",
            payload={},
            timeout_seconds=1,
            max_attempts=1,
        )
    with job_engine.begin() as db:
        claim = queue.claim(db)
    with job_engine.begin() as db:
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(started_at=datetime.now(UTC) - timedelta(seconds=5))
        )
        assert not queue.heartbeat(db, claim)
        assert not queue.complete(db, claim, {"synthetic": True})
        assert queue.recover(db) == 1
    row = job_row(job_engine, job["id"])
    assert row["status"] == "failed"
    assert row["error"] == "timeout"


def test_completion_and_enqueue_are_transactional(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        foreign = run_data(db, actors[1])
        with pytest.raises(ResourceNotFoundError):
            queue.enqueue(db, actor=actors[0], kind="system.ping", payload={}, run=foreign)
        assert db.execute(sa.select(sa.func.count()).select_from(s.jobs)).scalar_one() == 0
        job = queue.enqueue(
            db, actor=actors[0], kind="synthetic.success", payload={}, run=run_data(db, actors[0])
        )
    with job_engine.begin() as db:
        claim = queue.claim(db)
    with job_engine.connect() as db:
        transaction = db.begin()
        assert queue.complete(db, claim, {"synthetic": True})
        transaction.rollback()
    assert job_row(job_engine, job["id"])["status"] == "running"
    assert linked_run(job_engine, job["id"])["result"] is None
    with job_engine.begin() as db:
        assert queue.complete(db, claim, {"synthetic": True})
    assert job_row(job_engine, job["id"])["status"] == "succeeded"
    assert linked_run(job_engine, job["id"])["result"] == {"synthetic": True}


def test_worker_executes_only_registered_handler_as_recorded_owner(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind="synthetic.success",
            payload={"owner_id": str(actors[1].user_id)},
            run=run_data(db, actors[0]),
        )
        assert "lease_token" not in Repositories(db, actor=actors[0]).jobs.get(job["id"])
    assert Worker(job_engine, {"synthetic.success": synthetic_success}).run_once()
    assert job_row(job_engine, job["id"])["status"] == "succeeded"
    assert linked_run(job_engine, job["id"])["result"]["owner_id"] == str(actors[0].user_id)


@pytest.mark.parametrize(
    ("handler", "kind", "expected"),
    [
        (synthetic_failure, "synthetic.fail", "handler_failed"),
        (synthetic_invalid_payload, "synthetic.invalid", "invalid_payload"),
        (synthetic_invalid_result, "synthetic.invalid", "invalid_result"),
        (synthetic_crash, "synthetic.crash", "handler_crashed"),
        (synthetic_slow, "synthetic.slow", "timeout"),
        (system_ping, "unregistered.kind", "unknown_kind"),
    ],
)
def test_worker_failure_codes_timeout_and_private_logs(
    job_engine: Engine,
    actors: tuple[Actor, Actor],
    handler: Any,
    kind: str,
    expected: str,
    capfd: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO")
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind=kind,
            payload={},
            timeout_seconds=1 if expected == "timeout" else 10,
            max_attempts=1,
        )
    worker = Worker(
        job_engine,
        {
            "synthetic.fail": handler,
            "synthetic.invalid": handler,
            "synthetic.crash": handler,
            "synthetic.slow": handler,
        },
        settings=WorkerSettings(heartbeat_seconds=0.1, lease_seconds=2),
    )
    assert worker.run_once()
    row = job_row(job_engine, job["id"])
    assert row["status"] == "failed"
    assert row["error"] == expected
    logs = capfd.readouterr()
    assert "secret" not in logs.out + logs.err
    assert not mp.active_children()
    for line in logs.out.splitlines():
        event = json.loads(line)
        assert "payload" not in event
        assert "result" not in event


def test_worker_shutdown_stops_child_and_retries(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue(retry_base_seconds=0)
    with job_engine.begin() as db:
        job = queue.enqueue(db, actor=actors[0], kind="synthetic.slow", payload={})
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            Worker(job_engine, {"synthetic.slow": synthetic_slow}, queue=queue).run_once, stop
        )
        try:
            deadline = time.monotonic() + 5
            while job_row(job_engine, job["id"])["status"] != "running":
                assert time.monotonic() < deadline
                time.sleep(0.01)
        finally:
            stop.set()
        assert future.result(timeout=5)
    row = job_row(job_engine, job["id"])
    assert row["status"] == "queued"
    assert row["error"] == "worker_stopped"
    assert Worker(job_engine, {"synthetic.slow": system_ping}, queue=queue).run_once()
    assert job_row(job_engine, job["id"])["status"] == "succeeded"


def test_actual_worker_cli_once(job_engine: Engine, actors: tuple[Actor, Actor]) -> None:
    with job_engine.begin() as db:
        job = PostgresJobQueue().enqueue(db, actor=actors[0], kind="system.ping", payload={})
    url = job_engine.url.update_query_dict({"options": "-c role=experimentlab_app"})
    environment = {
        **os.environ,
        "DATABASE_URL": url.render_as_string(hide_password=False),
    }
    result = subprocess.run(
        [sys.executable, "-m", "experimentlab_api.worker", "--once"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0
    assert job_row(job_engine, job["id"])["status"] == "succeeded"
    assert "job_succeeded" in result.stdout


def test_foreign_run_reference_is_quarantined_without_modifying_other_owner(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        job = queue.enqueue(db, actor=actors[1], kind="system.ping", payload={})
        values = run_data(db, actors[0])
        run_id = db.execute(
            s.analysis_runs.insert()
            .values(**values, job_id=job["id"], created_by=actors[0].user_id)
            .returning(s.analysis_runs.c.id)
        ).scalar_one()
    with job_engine.begin() as db:
        assert queue.claim(db) is None
    assert job_row(job_engine, job["id"])["error"] == "invalid_reference"
    with job_engine.connect() as db:
        assert (
            db.execute(
                sa.select(s.analysis_runs.c.status).where(s.analysis_runs.c.id == run_id)
            ).scalar_one()
            == "queued"
        )


def test_locked_owner_does_not_block_other_owner_and_forged_claim_fails(
    job_engine: Engine,
    actors: tuple[Actor, Actor],
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        queue.enqueue(db, actor=actors[0], kind="system.ping", payload={})
        second = queue.enqueue(db, actor=actors[1], kind="system.ping", payload={})
    with job_engine.begin() as locked:
        locked.execute(
            sa.select(s.users.c.id).where(s.users.c.id == actors[0].user_id).with_for_update()
        )
        with job_engine.begin() as db:
            claim = queue.claim(db)
    assert claim.id == second["id"]
    forged = replace(claim, owner_id=actors[0].user_id)
    with job_engine.begin() as db:
        assert not queue.heartbeat(db, forged)
        assert not queue.complete(db, forged, {"synthetic": True})
        assert not queue.fail(db, forged, FailureCode.HANDLER_FAILED)
        assert queue.complete(db, claim, {"synthetic": True})


def test_future_jobs_and_inactive_owners_cannot_execute(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        job = queue.enqueue(db, actor=actors[0], kind="system.ping", payload={})
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(run_after=datetime.now(UTC) + timedelta(days=1))
        )
        assert queue.claim(db) is None
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(run_after=datetime.now(UTC) - timedelta(seconds=1))
        )
    with job_engine.begin() as db:
        claim = queue.claim(db)
        db.execute(
            s.users.update()
            .where(s.users.c.id == actors[0].user_id)
            .values(deleted_at=datetime.now(UTC))
        )
    with job_engine.begin() as db:
        assert not queue.heartbeat(db, claim)
        assert not queue.complete(db, claim, {"synthetic": True})
        assert queue.recover(db) == 1
        with pytest.raises(ResourceNotFoundError):
            queue.enqueue(db, actor=actors[0], kind="system.ping", payload={})
    assert job_row(job_engine, job["id"])["error"] == "inactive_owner"


def test_claim_rejects_snapshot_isolation_that_could_break_owner_quota(job_engine: Engine) -> None:
    with (
        job_engine.connect().execution_options(isolation_level="REPEATABLE READ") as db,
        pytest.raises(ValueError, match="READ COMMITTED"),
    ):
        PostgresJobQueue().claim(db)


def test_last_lease_recovery_is_terminal_and_failure_codes_are_closed(
    job_engine: Engine, actors: tuple[Actor, Actor]
) -> None:
    queue = PostgresJobQueue()
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind="system.ping",
            payload={},
            max_attempts=1,
            run=run_data(db, actors[0]),
        )
    with job_engine.begin() as db:
        claim = queue.claim(db)
        with pytest.raises(TypeError, match="safe failure"):
            queue.fail(db, claim, "secret exception text")
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == job["id"])
            .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
    with job_engine.begin() as db:
        assert queue.recover(db) == 1
        assert queue.claim(db) is None
    assert job_row(job_engine, job["id"])["status"] == "failed"
    assert job_row(job_engine, job["id"])["error"] == "lease_expired"
    assert linked_run(job_engine, job["id"])["status"] == "failed"


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "../untrusted.module"},
        {"timeout_seconds": 0},
        {"max_attempts": 11},
        {"payload": {"synthetic": float("nan")}},
        {"payload": {"synthetic": "x" * 65537}},
        {"run": {"job_id": uuid4()}},
    ],
)
def test_invalid_enqueue_is_rejected_without_persisting_a_job(
    job_engine: Engine, actors: tuple[Actor, Actor], overrides: dict[str, Any]
) -> None:
    values = {"actor": actors[0], "kind": "system.ping", "payload": {}, **overrides}
    with job_engine.begin() as db:
        with pytest.raises(ValueError, match=r"Invalid|Expected|JSON|queue assigns|range"):
            PostgresJobQueue().enqueue(db, **values)
        assert db.execute(sa.select(sa.func.count()).select_from(s.jobs)).scalar_one() == 0


def test_cli_graceful_sigterm_while_idle(job_engine: Engine, actors: tuple[Actor, Actor]) -> None:
    url = job_engine.url.update_query_dict({"options": "-c role=experimentlab_app"})
    process = subprocess.Popen(
        [sys.executable, "-m", "experimentlab_api.worker"],
        env={**os.environ, "DATABASE_URL": url.render_as_string(hide_password=False)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            line = pool.submit(process.stdout.readline).result(timeout=10)
        assert json.loads(line)["event"] == "worker_started"
        process.terminate()
        process.communicate(timeout=10)
        assert process.returncode == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)


def test_linux_parent_death_kills_calculation_and_new_worker_recovers(
    job_engine: Engine,
    actors: tuple[Actor, Actor],
    tmp_path: Path,
) -> None:
    pid_file = tmp_path / "synthetic-job-pid.txt"
    queue = PostgresJobQueue(retry_base_seconds=0)
    with job_engine.begin() as db:
        job = queue.enqueue(
            db,
            actor=actors[0],
            kind="synthetic.mark_sleep",
            payload={"synthetic_pid_file": str(pid_file)},
        )
    supervisor = mp.get_context("spawn").Process(
        target=running_worker, args=(job_engine.url.render_as_string(hide_password=False),)
    )
    supervisor.start()
    child_pid = None
    try:
        deadline = time.monotonic() + 10
        while not pid_file.exists():
            assert supervisor.is_alive()
            assert time.monotonic() < deadline
            time.sleep(0.01)
        child_pid = int(pid_file.read_text())
        supervisor.kill()
        supervisor.join(5)
        assert supervisor.exitcode == -signal.SIGKILL
        deadline = time.monotonic() + 5
        # An orphan may be a short-lived zombie until the system reaps it.
        while True:
            try:
                state = Path(f"/proc/{child_pid}/stat").read_text().split(")", 1)[1].split()[0]
            except FileNotFoundError:
                break
            if state == "Z":
                break
            assert time.monotonic() < deadline
            time.sleep(0.01)
        with job_engine.begin() as db:
            db.execute(
                s.jobs.update()
                .where(s.jobs.c.id == job["id"])
                .values(lease_expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
        assert Worker(
            job_engine, {"synthetic.mark_sleep": synthetic_success}, queue=queue
        ).run_once()
        assert job_row(job_engine, job["id"])["status"] == "succeeded"
    finally:
        if supervisor.is_alive():
            supervisor.kill()
            supervisor.join(5)
        supervisor.close()
        if child_pid is not None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(child_pid, signal.SIGKILL)

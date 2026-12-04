"""Migration lifecycle, real privileges, relational integrity and pre-registration."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import ROOT, migration_config, temporary_database
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from experimentlab_api.db import schema as s


def insert_id(db: Connection, table: sa.Table, **values: object) -> object:
    return db.execute(table.insert().values(**values).returning(table.c.id)).scalar_one()


def sample_graph(db: Connection) -> dict[str, object]:
    """Synthetic metadata only; no real user or experiment data."""
    user = insert_id(
        db, s.users, email=f"synthetic-{uuid4().hex}@example.invalid", password_hash="synthetic"
    )
    experiment = insert_id(db, s.experiments, owner_id=user, name="synthetic experiment")
    plan = insert_id(
        db, s.plan_versions, experiment_id=experiment, version=1, plan={"synthetic": True}
    )
    dataset = insert_id(
        db,
        s.datasets,
        owner_id=user,
        name="synthetic dataset",
        source="synthetic",
        classification="synthetic",
    )
    dataset_version = insert_id(
        db,
        s.dataset_versions,
        dataset_id=dataset,
        version=1,
        storage_uri="synthetic/fixture.parquet",
        sha256="a" * 64,
        row_count=0,
        schema={},
    )
    mapping = insert_id(db, s.column_mappings, dataset_version_id=dataset_version, mapping={})
    job = insert_id(db, s.jobs, owner_id=user, kind="synthetic")
    return {
        "experiment_id": experiment,
        "plan_version_id": plan,
        "dataset_version_id": dataset_version,
        "mapping_id": mapping,
        "job_id": job,
        "created_by": user,
        "run_type": "frequentist",
        "method": "synthetic_fixture",
        "engine_version": "0.1.0",
        "git_sha": "a" * 40,
        "lock_hash": "a" * 64,
    }


def test_upgrade_downgrade_reupgrade_and_metadata_parity() -> None:
    with temporary_database() as engine, engine.begin() as db:
        config = migration_config(db)
        command.upgrade(config, "head")
        assert set(sa.inspect(db).get_table_names()) == set(s.metadata.tables) | {"alembic_version"}
        assert compare_metadata(MigrationContext.configure(db), s.metadata) == []
        command.check(config)
        command.downgrade(config, "base")
        assert sa.inspect(db).get_table_names() == ["alembic_version"]
        assert db.exec_driver_sql("SELECT count(*) FROM alembic_version").scalar_one() == 0
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM pg_proc p JOIN pg_namespace n "
                "ON p.pronamespace = n.oid WHERE n.nspname = 'public' "
                "AND p.proname IN ('reject_locked_plan_update', 'reject_audit_mutation')"
            ).scalar_one()
            == 0
        )
        command.upgrade(config, "head")
        assert compare_metadata(MigrationContext.configure(db), s.metadata) == []
        assert db.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0003"


@pytest.mark.parametrize("runtime", [False, True])
def test_draft_edit_then_lock_and_new_version(db: Connection, runtime: bool) -> None:
    if runtime:
        db.exec_driver_sql("SET LOCAL ROLE experimentlab_app")
    graph = sample_graph(db)
    plan = graph["plan_version_id"]
    db.execute(
        s.plan_versions.update().where(s.plan_versions.c.id == plan).values(plan={"synthetic": 2})
    )
    db.execute(
        s.plan_versions.update()
        .where(s.plan_versions.c.id == plan)
        .values(content_hash="b" * 64, locked_at=datetime.now(UTC))
    )
    for values in [
        {"plan": {}},
        {"locked_at": None},
        {"content_hash": "c" * 64},
        {"change_reason": "edit"},
    ]:
        with pytest.raises(DBAPIError, match="Locked plan"), db.begin_nested():
            db.execute(
                s.plan_versions.update().where(s.plan_versions.c.id == plan).values(**values)
            )
    insert_id(
        db,
        s.plan_versions,
        experiment_id=graph["experiment_id"],
        version=2,
        plan={"synthetic": 3},
        change_reason="Synthetic revision",
    )
    assert db.execute(sa.select(sa.func.count()).select_from(s.plan_versions)).scalar_one() == 2


@pytest.mark.parametrize(
    "action",
    ["UPDATE audit_log SET action = 'changed'", "DELETE FROM audit_log", "TRUNCATE audit_log"],
)
def test_audit_trigger_rejects_mutation_even_as_owner(db: Connection, action: str) -> None:
    db.execute(s.audit_log.insert().values(entity="synthetic", entity_id=uuid4(), action="created"))
    with pytest.raises(DBAPIError, match="append-only"), db.begin_nested():
        db.exec_driver_sql(action)


@pytest.mark.parametrize(
    "action",
    ["UPDATE audit_log SET action = 'changed'", "DELETE FROM audit_log", "TRUNCATE audit_log"],
)
def test_runtime_role_cannot_change_audit(db: Connection, action: str) -> None:
    db.exec_driver_sql("SET LOCAL ROLE experimentlab_app")
    db.execute(s.audit_log.insert().values(entity="synthetic", entity_id=uuid4(), action="created"))
    assert db.execute(sa.select(sa.func.count()).select_from(s.audit_log)).scalar_one() == 1
    with pytest.raises(DBAPIError, match="permission denied"), db.begin_nested():
        db.exec_driver_sql(action)


def test_runtime_role_crud_and_no_ddl_or_role_escalation(db: Connection) -> None:
    db.exec_driver_sql("SET LOCAL ROLE experimentlab_app")
    graph = sample_graph(db)
    run = insert_id(db, s.analysis_runs, **graph)
    db.execute(s.analysis_runs.update().where(s.analysis_runs.c.id == run).values(status="running"))
    assert db.execute(sa.select(s.analysis_runs.c.status)).scalar_one() == "running"
    with pytest.raises(DBAPIError, match="must be owner"), db.begin_nested():
        db.exec_driver_sql("ALTER TABLE audit_log DISABLE TRIGGER audit_append_only")
    with pytest.raises(DBAPIError, match="permission denied"), db.begin_nested():
        db.exec_driver_sql("CREATE TABLE public.synthetic_forbidden (id int)")
    db.execute(s.analysis_runs.delete().where(s.analysis_runs.c.id == run))


@pytest.mark.parametrize(
    "field", ["plan_version_id", "mapping_id", "experiment_id", "dataset_version_id"]
)
def test_run_foreign_keys_reject_mismatched_references(db: Connection, field: str) -> None:
    first = sample_graph(db)
    second = sample_graph(db)
    first[field] = second[field]
    with pytest.raises(DBAPIError, match="foreign key"), db.begin_nested():
        insert_id(db, s.analysis_runs, **first)


def test_decision_must_use_run_from_same_experiment(db: Connection) -> None:
    first = sample_graph(db)
    second = sample_graph(db)
    run = insert_id(db, s.analysis_runs, **first)
    with pytest.raises(DBAPIError, match="foreign key"), db.begin_nested():
        insert_id(
            db,
            s.decisions,
            experiment_id=second["experiment_id"],
            run_id=run,
            decision="inconclusive",
            rationale="synthetic",
            decided_by=second["created_by"],
        )


@pytest.mark.parametrize(
    "values",
    [
        {"version": 0},
        {"locked_at": datetime.now(UTC)},
        {"version": 2, "change_reason": "  "},
        {"version": 2, "change_reason": None},
        {"content_hash": "bad"},
        {"plan": []},
    ],
)
def test_plan_constraints(db: Connection, values: dict[str, object]) -> None:
    graph = sample_graph(db)
    initial = {
        "experiment_id": graph["experiment_id"],
        "version": 3,
        "plan": {},
        "change_reason": "synthetic",
    }
    initial.update(values)
    with pytest.raises(DBAPIError, match="check constraint"), db.begin_nested():
        insert_id(db, s.plan_versions, **initial)


def test_unique_versions_and_quality_report(db: Connection) -> None:
    graph = sample_graph(db)
    with pytest.raises(DBAPIError, match="unique constraint"), db.begin_nested():
        insert_id(db, s.plan_versions, experiment_id=graph["experiment_id"], version=1, plan={})
    run = insert_id(db, s.analysis_runs, **graph)
    insert_id(db, s.quality_reports, run_id=run, overall_status="valid", checks=[])
    with pytest.raises(DBAPIError, match="unique constraint"), db.begin_nested():
        insert_id(db, s.quality_reports, run_id=run, overall_status="invalid", checks=[])


def test_synthetic_label_and_content_hash_constraints(db: Connection) -> None:
    graph = sample_graph(db)
    with pytest.raises(DBAPIError, match="check constraint"), db.begin_nested():
        insert_id(
            db,
            s.datasets,
            owner_id=graph["created_by"],
            name="synthetic",
            source="synthetic",
            classification="experimental",
        )
    with pytest.raises(DBAPIError, match="check constraint"), db.begin_nested():
        insert_id(
            db,
            s.dataset_versions,
            dataset_id=uuid4(),
            version=1,
            storage_uri="synthetic",
            sha256="wrong",
            row_count=-1,
            schema={},
        )


def test_account_data_cascades_but_audit_remains(db: Connection) -> None:
    graph = sample_graph(db)
    run = insert_id(db, s.analysis_runs, **graph)
    insert_id(db, s.quality_reports, run_id=run, overall_status="valid", checks=[])
    db.execute(
        s.audit_log.insert().values(
            entity="synthetic",
            entity_id=graph["experiment_id"],
            actor_id=graph["created_by"],
            action="created",
        )
    )
    db.execute(s.users.delete().where(s.users.c.id == graph["created_by"]))
    for table in (
        s.experiments,
        s.plan_versions,
        s.datasets,
        s.dataset_versions,
        s.column_mappings,
        s.jobs,
        s.analysis_runs,
        s.quality_reports,
    ):
        assert db.execute(sa.select(sa.func.count()).select_from(table)).scalar_one() == 0
    assert db.execute(sa.select(sa.func.count()).select_from(s.audit_log)).scalar_one() == 1


def test_bootstrap_rejects_preexisting_privileged_role(db: Connection) -> None:
    # Rolled back with the test transaction; never modifies an external role permanently.
    db.exec_driver_sql("ALTER ROLE experimentlab_app CREATEDB")
    with pytest.raises(DBAPIError, match="restricted NOLOGIN"), db.begin_nested():
        db.exec_driver_sql((ROOT / "apps/api/sql/bootstrap_roles.sql").read_text())


def test_lease_migration_requeues_legacy_running_jobs_and_clears_stale_results() -> None:
    with temporary_database() as engine, engine.begin() as db:
        config = migration_config(db)
        command.upgrade(config, "0002")
        values = sample_graph(db)
        run_id = insert_id(
            db,
            s.analysis_runs,
            **values,
            status="running",
            result={"synthetic": True},
            confirmatory=True,
        )
        db.execute(s.jobs.update().where(s.jobs.c.id == values["job_id"]).values(status="running"))
        command.upgrade(config, "head")
        job = db.execute(sa.select(s.jobs).where(s.jobs.c.id == values["job_id"])).mappings().one()
        assert job["status"] == "queued"
        assert job["lease_token"] is None
        run = (
            db.execute(sa.select(s.analysis_runs).where(s.analysis_runs.c.id == run_id))
            .mappings()
            .one()
        )
        assert run["status"] == "queued"
        assert run["result"] is None
        assert run["confirmatory"] is False

"""Real PostgreSQL tenant isolation with synthetic metadata and the runtime role."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from experimentlab_api.db import schema as s
from experimentlab_api.main import create_app
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError

RESOURCES = (
    "users",
    "datasets",
    "dataset_versions",
    "column_mappings",
    "experiments",
    "plan_versions",
    "jobs",
    "runs",
    "quality_reports",
    "artifacts",
    "decisions",
    "audit",
)


@dataclass
class SyntheticTenant:
    actor: Actor
    repositories: Repositories
    rows: dict[str, dict[str, Any]]


def synthetic_tenant(db: Connection) -> SyntheticTenant:
    user = db.execute(
        s.users.insert()
        .values(email=f"synthetic-{uuid4().hex}@example.invalid", password_hash="synthetic-secret")
        .returning(s.users.c.id)
    ).scalar_one()
    actor = Actor(user)
    r = Repositories(db, actor=actor)
    rows = {"users": r.users.get(user)}
    rows["datasets"] = r.datasets.create(
        {"name": "synthetic data", "source": "synthetic", "classification": "synthetic"}
    )
    rows["dataset_versions"] = r.dataset_versions.create(
        {
            "dataset_id": rows["datasets"]["id"],
            "version": 1,
            "storage_uri": "synthetic/fixture.parquet",
            "sha256": "a" * 64,
            "row_count": 0,
            "schema": {},
        }
    )
    rows["column_mappings"] = r.column_mappings.create(
        {"dataset_version_id": rows["dataset_versions"]["id"], "mapping": {"synthetic": True}}
    )
    rows["experiments"] = r.experiments.create({"name": "synthetic experiment"})
    rows["plan_versions"] = r.plan_versions.create(
        {"experiment_id": rows["experiments"]["id"], "version": 1, "plan": {"synthetic": True}}
    )
    rows["jobs"] = r.jobs.create({"kind": "synthetic"})
    rows["runs"] = r.runs.create(
        {
            "experiment_id": rows["experiments"]["id"],
            "plan_version_id": rows["plan_versions"]["id"],
            "dataset_version_id": rows["dataset_versions"]["id"],
            "mapping_id": rows["column_mappings"]["id"],
            "job_id": rows["jobs"]["id"],
            "run_type": "frequentist",
            "method": "synthetic_fixture",
            "engine_version": "0.1.0",
            "git_sha": "a" * 40,
            "lock_hash": "a" * 64,
        }
    )
    rows["quality_reports"] = r.quality_reports.create(
        {"run_id": rows["runs"]["id"], "overall_status": "valid", "checks": []}
    )
    rows["artifacts"] = r.artifacts.create(
        {
            "run_id": rows["runs"]["id"],
            "kind": "synthetic",
            "storage_uri": "synthetic/result.json",
            "sha256": "b" * 64,
        }
    )
    rows["decisions"] = r.decisions.create(
        {
            "experiment_id": rows["experiments"]["id"],
            "run_id": rows["runs"]["id"],
            "decision": "inconclusive",
            "rationale": "synthetic",
        }
    )
    rows["audit"] = r.audit.create(
        {
            "entity": "experiment",
            "entity_id": rows["experiments"]["id"],
            "action": "synthetic_created",
        }
    )
    return SyntheticTenant(actor, r, rows)


@pytest.fixture
def tenants(db: Connection) -> tuple[SyntheticTenant, SyntheticTenant]:
    db.exec_driver_sql("SET LOCAL ROLE experimentlab_app")
    return synthetic_tenant(db), synthetic_tenant(db)


@pytest.mark.parametrize("resource", RESOURCES)
def test_cross_user_get_and_list_are_scoped(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    resource: str,
) -> None:
    alice, bob = tenants
    repo = getattr(bob.repositories, resource)
    assert repo.get(bob.rows[resource]["id"]) == bob.rows[resource]
    with pytest.raises(ResourceNotFoundError, match=r"^Resource not found$"):
        repo.get(alice.rows[resource]["id"])
    assert [row["id"] for row in repo.list_page()] == [bob.rows[resource]["id"]]


@pytest.mark.parametrize(
    ("resource", "values"),
    [
        ("users", {"locale": "pt-BR"}),
        ("datasets", {"name": "synthetic changed"}),
        ("experiments", {"status": "archived"}),
        ("plan_versions", {"plan": {"synthetic": 2}}),
        ("jobs", {"run_after": datetime(2026, 12, 4, tzinfo=UTC)}),
        ("runs", {"status": "running"}),
    ],
)
def test_cross_user_update_cannot_modify_row(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    resource: str,
    values: dict[str, Any],
) -> None:
    alice, bob = tenants
    before = alice.rows[resource]
    with pytest.raises(ResourceNotFoundError):
        getattr(bob.repositories, resource).update(before["id"], values)
    assert getattr(alice.repositories, resource).get(before["id"]) == before
    updated = getattr(bob.repositories, resource).update(bob.rows[resource]["id"], values)
    for key, value in values.items():
        assert updated[key] == value


@pytest.mark.parametrize("resource", ["users", "datasets", "experiments", "jobs"])
def test_cross_user_delete_cannot_remove_row(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    resource: str,
) -> None:
    alice, bob = tenants
    with pytest.raises(ResourceNotFoundError):
        getattr(bob.repositories, resource).delete(alice.rows[resource]["id"])
    assert getattr(alice.repositories, resource).get(alice.rows[resource]["id"])
    getattr(bob.repositories, resource).delete(bob.rows[resource]["id"])
    with pytest.raises(ResourceNotFoundError):
        getattr(bob.repositories, resource).get(bob.rows[resource]["id"])


def run_values(tenant: SyntheticTenant) -> dict[str, Any]:
    return {
        key: value
        for key, value in tenant.rows["runs"].items()
        if key in tenant.repositories.runs.create_fields
    }


@pytest.mark.parametrize(
    "relationship",
    ["experiment_id", "plan_version_id", "dataset_version_id", "mapping_id", "job_id"],
)
def test_run_creation_rejects_foreign_relationships_atomically(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    relationship: str,
) -> None:
    alice, bob = tenants
    values = run_values(bob)
    values["job_id"] = None  # Do not collide with the fixture's existing job/run association.
    values[relationship] = alice.rows["runs"][relationship]
    with pytest.raises(ResourceNotFoundError):
        bob.repositories.runs.create(values)
    assert len(bob.repositories.runs.list_page()) == 1


@pytest.mark.parametrize(
    "resource",
    [
        "dataset_versions",
        "column_mappings",
        "plan_versions",
        "quality_reports",
        "artifacts",
        "decisions",
        "audit",
    ],
)
def test_child_insert_rejects_foreign_parent(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    resource: str,
) -> None:
    alice, bob = tenants
    repo = getattr(bob.repositories, resource)
    values = {
        key: value for key, value in alice.rows[resource].items() if key in repo.create_fields
    }
    if resource in ("dataset_versions", "plan_versions"):
        values.update(
            version=2, **({"change_reason": "synthetic"} if resource == "plan_versions" else {})
        )
    with pytest.raises(ResourceNotFoundError):
        repo.create(values)
    assert len(repo.list_page()) == 1


def test_public_catalog_and_children_are_read_only_and_runs_stay_private(
    db: Connection,
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, bob = tenants
    # Synthetic metadata modelling a public experimental dataset; no real rows.
    public = db.execute(
        s.datasets.insert()
        .values(name="synthetic public fixture", source="public", classification="experimental")
        .returning(s.datasets.c.id)
    ).scalar_one()
    version = db.execute(
        s.dataset_versions.insert()
        .values(
            dataset_id=public,
            version=1,
            storage_uri="synthetic/public.parquet",
            sha256="c" * 64,
            row_count=0,
            schema={},
        )
        .returning(s.dataset_versions.c.id)
    ).scalar_one()
    mapping = db.execute(
        s.column_mappings.insert()
        .values(dataset_version_id=version, mapping={})
        .returning(s.column_mappings.c.id)
    ).scalar_one()
    anonymous = Repositories(db, actor=Actor(None))
    for r in (alice.repositories, bob.repositories, anonymous):
        assert r.datasets.get(public)["owner_id"] is None
        assert r.dataset_versions.get(version)["dataset_id"] == public
        assert r.column_mappings.get(mapping)["dataset_version_id"] == version
        with pytest.raises(ResourceNotFoundError):
            r.datasets.update(public, {"name": "synthetic overwrite"})
        with pytest.raises(ResourceNotFoundError):
            r.datasets.delete(public)
        with pytest.raises(ResourceNotFoundError):
            r.dataset_versions.create(
                {
                    "dataset_id": public,
                    "version": 2,
                    "storage_uri": "synthetic",
                    "sha256": "a" * 64,
                    "row_count": 0,
                    "schema": {},
                }
            )
        with pytest.raises(ResourceNotFoundError):
            r.column_mappings.create({"dataset_version_id": version, "mapping": {}})
    assert [row["id"] for row in anonymous.datasets.list_page()] == [public]
    values = run_values(alice)
    values.update(dataset_version_id=version, mapping_id=mapping, job_id=None)
    run = alice.repositories.runs.create(values)
    assert alice.repositories.runs.get(run["id"])["dataset_version_id"] == version
    for r in (bob.repositories, anonymous):
        with pytest.raises(ResourceNotFoundError):
            r.runs.get(run["id"])


@pytest.mark.parametrize("resource", RESOURCES)
def test_anonymous_sees_no_private_metadata(
    db: Connection,
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    resource: str,
) -> None:
    alice, _ = tenants
    repo = getattr(Repositories(db, actor=Actor(None)), resource)
    with pytest.raises(ResourceNotFoundError):
        repo.get(alice.rows[resource]["id"])
    assert repo.list_page() == []
    with pytest.raises(ResourceNotFoundError):
        repo.create({})


def test_list_filters_and_pagination_still_apply_scope(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, bob = tenants
    repo = bob.repositories.plan_versions
    assert repo.list_page(filters={"experiment_id": alice.rows["experiments"]["id"]}) == []
    assert len(repo.list_page(filters={"experiment_id": bob.rows["experiments"]["id"]})) == 1
    for name in ("synthetic A", "synthetic B"):
        bob.repositories.experiments.create({"name": name})
    pages = [bob.repositories.experiments.list_page(limit=1, offset=i)[0]["id"] for i in range(3)]
    assert len(set(pages)) == 3
    assert alice.rows["experiments"]["id"] not in pages
    for args in (
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"filters": {"name; DROP TABLE users": "x"}},
    ):
        with pytest.raises(ValueError, match=r"Expected|Unsupported"):
            repo.list_page(**args)
    assert (
        bob.repositories.audit.list_page(
            filters={
                "entity": "experiment",
                "entity_id": alice.rows["experiments"]["id"],
            }
        )
        == []
    )
    assert (
        len(
            bob.repositories.audit.list_page(
                filters={
                    "entity": "experiment",
                    "entity_id": bob.rows["experiments"]["id"],
                }
            )
        )
        == 1
    )


def test_ownership_and_link_ids_cannot_be_mass_assigned(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, bob = tenants
    with pytest.raises(ValueError, match="Unsupported"):
        bob.repositories.experiments.create({"name": "synthetic", "owner_id": alice.actor.user_id})
    with pytest.raises(ValueError, match="Unsupported"):
        bob.repositories.runs.create({**run_values(bob), "created_by": alice.actor.user_id})
    with pytest.raises(ValueError, match="Unsupported"):
        bob.repositories.audit.create(
            {
                "entity": "experiment",
                "entity_id": bob.rows["experiments"]["id"],
                "action": "synthetic",
                "actor_id": alice.actor.user_id,
            }
        )
    for values in (
        {"owner_id": alice.actor.user_id},
        {"id": uuid4()},
        {"created_at": datetime.now(UTC)},
    ):
        with pytest.raises(ValueError, match="Unsupported"):
            bob.repositories.experiments.update(bob.rows["experiments"]["id"], values)
    with pytest.raises(ValueError, match="Unsupported"):
        bob.repositories.runs.update(
            bob.rows["runs"]["id"], {"dataset_version_id": alice.rows["dataset_versions"]["id"]}
        )


def test_profile_never_returns_password_hash(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, _ = tenants
    assert "password_hash" not in alice.rows["users"]
    assert "synthetic-secret" not in str(alice.repositories.users.list_page())


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_and_foreign_ids_share_http_404_contract(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
    method: str,
) -> None:
    alice, bob = tenants
    app = create_app()

    # Test-only adapter. Authentication/session endpoints remain T2.6.
    @app.get("/test/experiments/{resource_id}")
    async def get_experiment(resource_id: UUID) -> dict[str, Any]:
        return bob.repositories.experiments.get(resource_id)

    @app.patch("/test/experiments/{resource_id}")
    async def update_experiment(resource_id: UUID) -> dict[str, Any]:
        return bob.repositories.experiments.update(resource_id, {"name": "synthetic updated"})

    @app.delete("/test/experiments/{resource_id}")
    async def delete_experiment(resource_id: UUID) -> None:
        bob.repositories.experiments.delete(resource_id)

    with TestClient(app) as client:
        assert (
            client.request(method, f"/test/experiments/{bob.rows['experiments']['id']}").status_code
            == 200
        )
        responses = [
            client.request(method, f"/test/experiments/{identifier}")
            for identifier in (alice.rows["experiments"]["id"], uuid4())
        ]
    for response in responses:
        assert response.status_code == 404
        assert response.headers["content-type"] == "application/problem+json"
        body = response.json()
        assert body["status"] == 404
        assert "synthetic experiment" not in response.text
        assert body["request_id"] == response.headers["x-request-id"]
    left, right = [r.json() for r in responses]
    for key in ("request_id", "instance"):
        left.pop(key)
        right.pop(key)
    assert left == right


def test_same_owner_mismatched_plan_and_mapping_are_also_rejected(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, _ = tenants
    second_experiment = alice.repositories.experiments.create({"name": "synthetic second"})
    values = run_values(alice)
    values.update(experiment_id=second_experiment["id"], job_id=None)
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.runs.create(values)
    second_version = alice.repositories.dataset_versions.create(
        {
            "dataset_id": alice.rows["datasets"]["id"],
            "version": 2,
            "storage_uri": "synthetic/v2.parquet",
            "sha256": "c" * 64,
            "row_count": 0,
            "schema": {},
        }
    )
    values = run_values(alice)
    values.update(dataset_version_id=second_version["id"], job_id=None)
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.runs.create(values)


def test_soft_deleted_actor_loses_private_access(
    db: Connection,
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, _ = tenants
    db.execute(
        s.users.update()
        .where(s.users.c.id == alice.actor.user_id)
        .values(deleted_at=datetime.now(UTC))
    )
    for resource in RESOURCES:
        repo = getattr(alice.repositories, resource)
        with pytest.raises(ResourceNotFoundError):
            repo.get(alice.rows[resource]["id"])
        assert repo.list_page() == []
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.experiments.create({"name": "synthetic denied"})
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.experiments.update(
            alice.rows["experiments"]["id"], {"name": "synthetic denied"}
        )
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.experiments.delete(alice.rows["experiments"]["id"])


def test_existing_inconsistent_cross_owner_run_is_hidden(
    db: Connection,
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, bob = tenants
    values = run_values(alice)
    values.update(
        dataset_version_id=bob.rows["dataset_versions"]["id"],
        mapping_id=bob.rows["column_mappings"]["id"],
        job_id=None,
        created_by=alice.actor.user_id,
    )
    identifier = db.execute(
        s.analysis_runs.insert().values(**values).returning(s.analysis_runs.c.id)
    ).scalar_one()
    for r in (alice.repositories, bob.repositories):
        with pytest.raises(ResourceNotFoundError):
            r.runs.get(identifier)


def test_repositories_never_commit_and_roll_back_as_one_use_case(
    db: Connection,
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, _ = tenants
    identifier = None

    def failed_use_case() -> None:
        nonlocal identifier
        with db.begin_nested():
            row = alice.repositories.experiments.create({"name": "synthetic atomic"})
            identifier = row["id"]
            alice.repositories.audit.create(
                {"entity": "experiment", "entity_id": identifier, "action": "created"}
            )
            raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError, match="synthetic failure"):
        failed_use_case()
    with pytest.raises(ResourceNotFoundError):
        alice.repositories.experiments.get(identifier)
    assert len(alice.repositories.audit.list_page()) == 1


def test_locked_plan_database_protection_survives_repository_writes(
    tenants: tuple[SyntheticTenant, SyntheticTenant],
) -> None:
    alice, _ = tenants
    repo = alice.repositories.plan_versions
    identifier = alice.rows["plan_versions"]["id"]
    repo.update(identifier, {"locked_at": datetime.now(UTC), "content_hash": "d" * 64})
    with pytest.raises(IntegrityError, match="Locked plan"):
        repo.update(identifier, {"plan": {"synthetic": "overwrite"}})


def test_explicit_actor_required(db: Connection) -> None:
    with pytest.raises(TypeError):
        Repositories(db)
    with pytest.raises(TypeError):
        Repositories(db, actor=None)
    with pytest.raises(TypeError):
        Actor("untrusted-string")

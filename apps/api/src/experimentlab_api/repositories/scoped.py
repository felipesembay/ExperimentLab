"""SQLAlchemy Core repositories with deny-by-default ownership predicates.

All data statements carry a scope predicate, including INSERT ... SELECT and
UPDATE/DELETE ... RETURNING. No commit, actor lookup by email, or admin bypass.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.engine import Connection
from sqlalchemy.sql.elements import ColumnElement

from experimentlab_api.db import schema as s

type Record = dict[str, Any]


class ResourceNotFoundError(Exception):
    """Missing and inaccessible resources deliberately have the same error."""

    def __init__(self) -> None:
        super().__init__("Resource not found")


@dataclass(frozen=True)
class Actor:
    """Trusted authentication context; None explicitly means public read-only."""

    user_id: UUID | None
    read_only: bool = False

    def __post_init__(self) -> None:
        if self.user_id is not None and not isinstance(self.user_id, UUID):
            raise TypeError("Actor user_id must be a UUID or None")
        if not isinstance(self.read_only, bool):
            raise TypeError("Actor read_only must be a bool")


# Only existing entities in this closed registry may be addressed by audit rows.
_AUDITED = {
    "user": s.users,
    "dataset": s.datasets,
    "dataset_version": s.dataset_versions,
    "column_mapping": s.column_mappings,
    "experiment": s.experiments,
    "plan_version": s.plan_versions,
    "job": s.jobs,
    "run": s.analysis_runs,
    "quality_report": s.quality_reports,
    "artifact": s.artifacts,
    "decision": s.decisions,
}


def _scope(table: sa.Table, actor: Actor, *, write: bool = False) -> ColumnElement[bool]:
    if write and actor.read_only:
        return sa.false()

    def owned(column: sa.Column[Any]) -> ColumnElement[bool]:
        return column.in_(
            sa.select(s.users.c.id).where(
                s.users.c.id == actor.user_id, s.users.c.deleted_at.is_(None)
            )
        )

    def linked(
        column: sa.Column[Any], parent: sa.Table, *, mutate: bool = write
    ) -> ColumnElement[bool]:
        return column.in_(sa.select(parent.c.id).where(_scope(parent, actor, write=mutate)))

    if table is s.users:
        return sa.and_(table.c.id == actor.user_id, table.c.deleted_at.is_(None))
    if table is s.datasets:
        private = owned(table.c.owner_id)
        return (
            private
            if write
            else sa.or_(private, sa.and_(table.c.owner_id.is_(None), table.c.source == "public"))
        )
    if table is s.experiments or table is s.jobs:
        return owned(table.c.owner_id)
    if table is s.dataset_versions:
        return linked(table.c.dataset_id, s.datasets)
    if table is s.column_mappings:
        return linked(table.c.dataset_version_id, s.dataset_versions)
    if table is s.plan_versions:
        return linked(table.c.experiment_id, s.experiments)
    if table is s.analysis_runs:
        return sa.and_(
            owned(table.c.created_by),
            linked(table.c.experiment_id, s.experiments),
            linked(table.c.plan_version_id, s.plan_versions),
            # A private run may analyse a visible public dataset and public mapping.
            linked(table.c.dataset_version_id, s.dataset_versions, mutate=False),
            linked(table.c.mapping_id, s.column_mappings, mutate=False),
            sa.or_(table.c.job_id.is_(None), linked(table.c.job_id, s.jobs)),
        )
    if table is s.quality_reports or table is s.artifacts:
        return linked(table.c.run_id, s.analysis_runs)
    if table is s.decisions:
        return sa.and_(
            owned(table.c.decided_by),
            linked(table.c.experiment_id, s.experiments),
            linked(table.c.run_id, s.analysis_runs),
        )
    if table is s.audit_log:
        return sa.and_(
            owned(table.c.actor_id),
            sa.or_(
                *[
                    sa.and_(
                        table.c.entity == entity, linked(table.c.entity_id, parent, mutate=True)
                    )
                    for entity, parent in _AUDITED.items()
                ]
            ),
        )
    raise ValueError("No ownership policy for table")


class _Repository:
    table: ClassVar[sa.Table]
    create_fields: ClassVar[frozenset[str]] = frozenset()
    update_fields: ClassVar[frozenset[str]] = frozenset()
    actor_field: ClassVar[str | None] = None
    deletable: ClassVar[bool] = False
    # Parent tables whose *ownership*, rather than visibility, is needed on insert.
    owned_parents: ClassVar[tuple[sa.Table, ...]] = ()
    extra_filter_fields: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, connection: Connection, *, actor: Actor) -> None:
        if not isinstance(actor, Actor):
            raise TypeError("An explicit Actor is required")
        self._db = connection
        self._actor = actor

    def _columns(self) -> list[sa.Column[Any]]:
        return [
            column for column in self.table.c if column.name not in {"password_hash", "lease_token"}
        ]

    def get(self, resource_id: UUID | int) -> Record:
        row = (
            self._db.execute(
                sa.select(*self._columns()).where(
                    self.table.c.id == resource_id, _scope(self.table, self._actor)
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise ResourceNotFoundError()
        return dict(row)

    def get_for_update(self, resource_id: UUID | int) -> Record:
        row = (
            self._db.execute(
                sa.select(*self._columns())
                .where(self.table.c.id == resource_id, _scope(self.table, self._actor, write=True))
                .with_for_update()
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise ResourceNotFoundError()
        return dict(row)

    def list_page(
        self, *, limit: int = 50, offset: int = 0, filters: Mapping[str, UUID | str] | None = None
    ) -> list[Record]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Expected 1 <= limit <= 100 and offset >= 0")
        filters = filters or {}
        foreign_columns = {fk.parent.name for fk in self.table.foreign_keys}
        # Only fixed FK names are filters; no arbitrary column/SQL expressions.
        if set(filters) - (foreign_columns | self.extra_filter_fields):
            raise ValueError("Unsupported list filter")
        statement = sa.select(*self._columns()).where(_scope(self.table, self._actor))
        for key, value in filters.items():
            statement = statement.where(self.table.c[key] == value)
        statement = statement.order_by(self.table.c.id).limit(limit).offset(offset)
        return [dict(row) for row in self._db.execute(statement).mappings()]

    def _reference_checks(self, values: Mapping[str, Any]) -> list[ColumnElement[bool]]:
        checks: list[ColumnElement[bool]] = []
        for constraint in self.table.foreign_key_constraints:
            pairs = [(fk.parent.name, fk.column) for fk in constraint.elements]
            # All linking IDs are supplied on create; optional NULL FKs have no target.
            if any(values.get(name) is None for name, _ in pairs):
                continue
            parent = pairs[0][1].table
            checks.append(
                sa.select(parent.c.id)
                .where(
                    _scope(parent, self._actor, write=parent in self.owned_parents),
                    *[column == values[name] for name, column in pairs],
                )
                .exists()
            )
        if self.table is s.audit_log:
            audited_parent = _AUDITED.get(values["entity"])
            if audited_parent is None:
                raise ValueError("Unsupported audit entity")
            checks.append(
                sa.select(audited_parent.c.id)
                .where(
                    audited_parent.c.id == values["entity_id"],
                    _scope(audited_parent, self._actor, write=True),
                )
                .exists()
            )
        return checks

    def create(self, values: Mapping[str, Any]) -> Record:
        if self._actor.user_id is None or self._actor.read_only:
            raise ResourceNotFoundError()
        if not self.create_fields or set(values) - self.create_fields:
            raise ValueError("Unsupported create fields")
        data = dict(values)
        if self.actor_field:
            data[self.actor_field] = self._actor.user_id
        required = {
            c.name
            for c in self.table.c
            if not c.nullable and c.server_default is None and not c.primary_key
        }
        if required - data.keys():
            raise ValueError("Missing required create fields")
        if self.table is s.datasets and data["source"] == "public":
            raise ValueError("Public catalog writes require a separate trusted ingestion path")
        active = sa.select(s.users.c.id).where(_scope(s.users, self._actor)).exists()
        query = sa.select(
            *[sa.literal(value, type_=self.table.c[key].type) for key, value in data.items()]
        ).where(active, *self._reference_checks(data))
        statement = self.table.insert().from_select(list(data), query).returning(*self._columns())
        row = self._db.execute(statement).mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError()
        return dict(row)

    def update(self, resource_id: UUID | int, values: Mapping[str, Any]) -> Record:
        if not values or set(values) - self.update_fields:
            raise ValueError("Unsupported update fields")
        # Relationship IDs, ownership and provenance identities cannot be reassigned.
        statement = (
            self.table.update()
            .where(self.table.c.id == resource_id, _scope(self.table, self._actor, write=True))
            .values(**dict(values))
        )
        row = self._db.execute(statement.returning(*self._columns())).mappings().one_or_none()
        if row is None:
            raise ResourceNotFoundError()
        return dict(row)

    def delete(self, resource_id: UUID | int) -> None:
        if not self.deletable:
            raise ValueError("Deletion is only supported for owned lifecycle roots and jobs")
        row = self._db.execute(
            self.table.delete()
            .where(self.table.c.id == resource_id, _scope(self.table, self._actor, write=True))
            .returning(self.table.c.id)
        ).one_or_none()
        if row is None:
            raise ResourceNotFoundError()


class UsersRepository(_Repository):
    def lock_self(self) -> None:
        row = self._db.execute(
            sa.select(s.users.c.id)
            .where(_scope(s.users, self._actor, write=True))
            .with_for_update()
        ).first()
        if row is None:
            raise ResourceNotFoundError()

    table = s.users
    update_fields = frozenset({"locale"})
    deletable = True


class DatasetsRepository(_Repository):
    table = s.datasets
    create_fields = frozenset({"name", "source", "classification", "license"})
    update_fields = frozenset({"name", "license"})
    actor_field = "owner_id"
    deletable = True


class DatasetVersionsRepository(_Repository):
    table = s.dataset_versions
    create_fields = frozenset(
        {"dataset_id", "version", "storage_uri", "sha256", "row_count", "schema", "provenance"}
    )
    owned_parents = (s.datasets,)


class ColumnMappingsRepository(_Repository):
    table = s.column_mappings
    create_fields = frozenset({"dataset_version_id", "mapping"})
    owned_parents = (s.dataset_versions,)


class ExperimentsRepository(_Repository):
    table = s.experiments
    create_fields = frozenset({"name"})
    update_fields = frozenset({"name", "status"})
    actor_field = "owner_id"
    deletable = True


class PlanVersionsRepository(_Repository):
    def by_number(self, experiment_id: UUID, number: int) -> Record:
        rows = self.versions(experiment_id, number=number, limit=1)
        if not rows:
            raise ResourceNotFoundError()
        return rows[0]

    def versions(
        self, experiment_id: UUID, *, number: int | None = None, limit: int = 50, offset: int = 0
    ) -> list[Record]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Invalid pagination")
        query = sa.select(*self._columns()).where(
            s.plan_versions.c.experiment_id == experiment_id, _scope(self.table, self._actor)
        )
        if number is not None:
            query = query.where(s.plan_versions.c.version == number)
        return [
            dict(row)
            for row in self._db.execute(
                query.order_by(s.plan_versions.c.version.desc()).limit(limit).offset(offset)
            ).mappings()
        ]

    table = s.plan_versions
    create_fields = frozenset({"experiment_id", "version", "plan", "change_reason"})
    update_fields = frozenset({"plan", "content_hash", "locked_at", "change_reason"})
    owned_parents = (s.experiments,)


class JobsRepository(_Repository):
    def count_pending(self) -> int:
        return self._db.execute(
            sa.select(sa.func.count())
            .select_from(s.jobs)
            .where(_scope(s.jobs, self._actor), s.jobs.c.status.in_(("queued", "running")))
        ).scalar_one()

    table = s.jobs
    create_fields = frozenset({"kind", "payload", "max_attempts", "run_after", "timeout_seconds"})
    # Execution/lease transitions belong to JobQueue, not application CRUD.
    update_fields = frozenset({"run_after"})
    actor_field = "owner_id"
    deletable = True


class RunsRepository(_Repository):
    def history(
        self,
        *,
        experiment_id: UUID | None = None,
        status: str | None = None,
        run_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Record]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Invalid pagination")
        query = sa.select(*self._columns()).where(_scope(self.table, self._actor))
        for key, value in {
            "experiment_id": experiment_id,
            "status": status,
            "run_type": run_type,
        }.items():
            if value is not None:
                query = query.where(self.table.c[key] == value)
        query = query.order_by(self.table.c.created_at.desc(), self.table.c.id.desc())
        return [dict(row) for row in self._db.execute(query.limit(limit).offset(offset)).mappings()]

    def has_reference(
        self, *, plan_id: UUID | None = None, experiment_id: UUID | None = None
    ) -> bool:
        if (plan_id is None) == (experiment_id is None):
            raise ValueError("Choose exactly one parent")
        condition = (
            s.analysis_runs.c.plan_version_id == plan_id
            if plan_id is not None
            else s.analysis_runs.c.experiment_id == experiment_id
        )
        return bool(
            self._db.execute(
                sa.select(
                    sa.select(s.analysis_runs.c.id)
                    .where(_scope(self.table, self._actor), condition)
                    .exists()
                )
            ).scalar_one()
        )

    table = s.analysis_runs
    create_fields = frozenset(
        {
            "experiment_id",
            "plan_version_id",
            "dataset_version_id",
            "mapping_id",
            "job_id",
            "run_type",
            "method",
            "params",
            "seed",
            "engine_version",
            "git_sha",
            "lock_hash",
        }
    )
    update_fields = frozenset(
        {"status", "confirmatory", "result", "warnings", "duration_ms", "started_at", "finished_at"}
    )
    actor_field = "created_by"
    owned_parents = (s.experiments, s.plan_versions, s.jobs)


class QualityReportsRepository(_Repository):
    table = s.quality_reports
    create_fields = frozenset({"run_id", "overall_status", "checks"})
    owned_parents = (s.analysis_runs,)


class ArtifactsRepository(_Repository):
    table = s.artifacts
    create_fields = frozenset({"run_id", "kind", "storage_uri", "sha256"})
    owned_parents = (s.analysis_runs,)


class DecisionsRepository(_Repository):
    table = s.decisions
    create_fields = frozenset(
        {"experiment_id", "run_id", "decision", "rationale", "policy_version", "evidence"}
    )
    actor_field = "decided_by"
    owned_parents = (s.experiments, s.analysis_runs)


class AuditRepository(_Repository):
    def for_experiment(self, experiment_id: UUID, limit: int, offset: int) -> list[Record]:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Invalid pagination")
        related = []
        for entity, parent in (
            ("plan_version", s.plan_versions),
            ("run", s.analysis_runs),
            ("decision", s.decisions),
        ):
            related.append(
                sa.and_(
                    s.audit_log.c.entity == entity,
                    s.audit_log.c.entity_id.in_(
                        sa.select(parent.c.id).where(
                            parent.c.experiment_id == experiment_id, _scope(parent, self._actor)
                        )
                    ),
                )
            )
        condition = sa.or_(
            sa.and_(s.audit_log.c.entity == "experiment", s.audit_log.c.entity_id == experiment_id),
            *related,
        )
        query = (
            sa.select(*self._columns())
            .where(_scope(self.table, self._actor), condition)
            .order_by(s.audit_log.c.id)
            .limit(limit)
            .offset(offset)
        )
        return [dict(row) for row in self._db.execute(query).mappings()]

    table = s.audit_log
    create_fields = frozenset({"entity", "entity_id", "action", "before", "after"})
    actor_field = "actor_id"
    # Logical references deliberately lack FKs so lifecycle deletion preserves audit.
    extra_filter_fields = frozenset({"entity", "entity_id"})


class Repositories:
    """One connection and explicit trusted actor per use case; no implicit commits."""

    def __init__(self, connection: Connection, *, actor: Actor) -> None:
        self.users = UsersRepository(connection, actor=actor)
        self.datasets = DatasetsRepository(connection, actor=actor)
        self.dataset_versions = DatasetVersionsRepository(connection, actor=actor)
        self.column_mappings = ColumnMappingsRepository(connection, actor=actor)
        self.experiments = ExperimentsRepository(connection, actor=actor)
        self.plan_versions = PlanVersionsRepository(connection, actor=actor)
        self.jobs = JobsRepository(connection, actor=actor)
        self.runs = RunsRepository(connection, actor=actor)
        self.quality_reports = QualityReportsRepository(connection, actor=actor)
        self.artifacts = ArtifactsRepository(connection, actor=actor)
        self.decisions = DecisionsRepository(connection, actor=actor)
        self.audit = AuditRepository(connection, actor=actor)

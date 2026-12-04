"""PostgreSQL MVP schema (architecture §5). No connections or ORM side effects.

Use Core metadata as the schema source of truth; repositories will use synchronous
SQLAlchemy/psycopg transactions. Historical Alembic revisions contain frozen DDL.
"""

from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

metadata = sa.MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)


def identity() -> sa.Column[Any]:
    return sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()"))


def created_at() -> sa.Column[Any]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


def object_column(name: str, *, nullable: bool = False) -> sa.Column[Any]:
    return sa.Column(
        name, JSONB, nullable=nullable, server_default=None if nullable else sa.text("'{}'::jsonb")
    )


def sha_check(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} ~ '^[0-9a-f]{{64}}$'", name=f"{column}_hex")


users = sa.Table(
    "users",
    metadata,
    identity(),
    sa.Column("email", sa.Text, nullable=False, unique=True),
    sa.Column("password_hash", sa.Text, nullable=False),
    sa.Column("locale", sa.Text, nullable=False, server_default="en"),
    created_at(),
    sa.Column("deleted_at", sa.DateTime(timezone=True)),
    sa.CheckConstraint(
        "email = lower(btrim(email)) AND length(email) > 0", name="email_normalized"
    ),
    sa.CheckConstraint("locale IN ('en', 'pt-BR')", name="locale"),
)

auth_sessions = sa.Table(
    "auth_sessions",
    metadata,
    sa.Column("token_hash", sa.String(64), primary_key=True),
    sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), index=True),
    created_at(),
    sa.Column(
        "last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    ),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
    sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
    sha_check("token_hash"),
    sa.CheckConstraint("expires_at > created_at AND idle_expires_at <= expires_at", name="expiry"),
)

auth_rate_limits = sa.Table(
    "auth_rate_limits",
    metadata,
    sa.Column("key", sa.String(64), primary_key=True),
    sa.Column("window_start", sa.DateTime(timezone=True), nullable=False, index=True),
    sa.Column("hits", sa.Integer, nullable=False),
    sha_check("key"),
    sa.CheckConstraint("hits > 0", name="hits_positive"),
)

datasets = sa.Table(
    "datasets",
    metadata,
    identity(),
    sa.Column("owner_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), index=True),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("source", sa.Text, nullable=False),
    sa.Column("classification", sa.Text, nullable=False),
    sa.Column("license", sa.Text),
    created_at(),
    sa.CheckConstraint("source IN ('upload', 'public', 'synthetic')", name="source"),
    sa.CheckConstraint(
        "classification IN ('experimental', 'observational', 'synthetic')", name="classification"
    ),
    sa.CheckConstraint(
        "(source = 'synthetic') = (classification = 'synthetic')", name="synthetic_label"
    ),
    sa.CheckConstraint("owner_id IS NOT NULL OR source = 'public'", name="public_owner"),
)

dataset_versions = sa.Table(
    "dataset_versions",
    metadata,
    identity(),
    sa.Column(
        "dataset_id", sa.Uuid, sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    ),
    sa.Column("version", sa.Integer, nullable=False),
    sa.Column("storage_uri", sa.Text, nullable=False),
    sa.Column("format", sa.Text, nullable=False, server_default="parquet"),
    sa.Column("sha256", sa.String(64), nullable=False),
    sa.Column("row_count", sa.BigInteger, nullable=False),
    sa.Column("schema", JSONB, nullable=False),
    object_column("provenance"),
    created_at(),
    sa.UniqueConstraint("dataset_id", "version"),
    sa.CheckConstraint("version > 0", name="version_positive"),
    sa.CheckConstraint("row_count >= 0", name="rows_nonnegative"),
    sa.CheckConstraint("format = 'parquet'", name="parquet"),
    sha_check("sha256"),
    sa.CheckConstraint("jsonb_typeof(schema) = 'object'", name="schema_object"),
    sa.CheckConstraint("jsonb_typeof(provenance) = 'object'", name="provenance_object"),
)

column_mappings = sa.Table(
    "column_mappings",
    metadata,
    identity(),
    sa.Column(
        "dataset_version_id",
        sa.Uuid,
        sa.ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("mapping", JSONB, nullable=False),
    created_at(),
    sa.UniqueConstraint("id", "dataset_version_id"),
    sa.CheckConstraint("jsonb_typeof(mapping) = 'object'", name="mapping_object"),
)

experiments = sa.Table(
    "experiments",
    metadata,
    identity(),
    sa.Column(
        "owner_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("name", sa.Text, nullable=False),
    sa.Column("status", sa.Text, nullable=False, server_default="draft"),
    created_at(),
    sa.CheckConstraint(
        "status IN ('draft', 'locked', 'running', 'analysed', 'decided', 'archived')", name="status"
    ),
)

plan_versions = sa.Table(
    "plan_versions",
    metadata,
    identity(),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column("version", sa.Integer, nullable=False),
    sa.Column("plan", JSONB, nullable=False),
    sa.Column("content_hash", sa.String(64)),
    sa.Column("locked_at", sa.DateTime(timezone=True)),
    sa.Column("change_reason", sa.Text),
    created_at(),
    sa.UniqueConstraint("experiment_id", "version"),
    sa.UniqueConstraint("id", "experiment_id"),
    sa.CheckConstraint("version > 0", name="version_positive"),
    sa.CheckConstraint("jsonb_typeof(plan) = 'object'", name="plan_object"),
    sha_check("content_hash"),
    sa.CheckConstraint("locked_at IS NULL OR content_hash IS NOT NULL", name="locked_hash"),
    sa.CheckConstraint(
        "version = 1 OR (change_reason IS NOT NULL AND length(btrim(change_reason)) > 0)",
        name="change_reason_required",
    ),
)

jobs = sa.Table(
    "jobs",
    metadata,
    identity(),
    sa.Column(
        "owner_id",
        sa.Uuid,
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("kind", sa.Text, nullable=False),
    object_column("payload"),
    sa.Column("status", sa.Text, nullable=False, server_default="queued"),
    sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
    sa.Column("max_attempts", sa.Integer, nullable=False, server_default="3"),
    sa.Column(
        "run_after", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    ),
    sa.Column("heartbeat_at", sa.DateTime(timezone=True)),
    sa.Column("lease_token", sa.Uuid),
    sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
    sa.Column("timeout_seconds", sa.Integer, nullable=False, server_default="300"),
    sa.Column("started_at", sa.DateTime(timezone=True)),
    sa.Column("finished_at", sa.DateTime(timezone=True)),
    sa.Column("error", sa.Text),
    created_at(),
    sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="status"),
    sa.CheckConstraint("attempts >= 0 AND max_attempts > 0", name="attempts"),
    sa.CheckConstraint("timeout_seconds > 0", name="timeout_positive"),
    sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="payload_object"),
    sa.CheckConstraint(
        "(status = 'running' AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL) "
        "OR (status <> 'running' AND lease_token IS NULL AND lease_expires_at IS NULL)",
        name="lease_state",
    ),
)
sa.Index(
    "ix_jobs_claim",
    jobs.c.run_after,
    jobs.c.created_at,
    postgresql_where=sa.text("status = 'queued'"),
)
sa.Index(
    "ix_jobs_recovery", jobs.c.lease_expires_at, postgresql_where=sa.text("status = 'running'")
)

analysis_runs = sa.Table(
    "analysis_runs",
    metadata,
    identity(),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("plan_version_id", sa.Uuid, nullable=False),
    sa.Column(
        "dataset_version_id",
        sa.Uuid,
        sa.ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("mapping_id", sa.Uuid, nullable=False),
    sa.Column("job_id", sa.Uuid, sa.ForeignKey("jobs.id", ondelete="SET NULL"), unique=True),
    sa.Column("run_type", sa.Text, nullable=False),
    sa.Column("method", sa.Text, nullable=False),
    object_column("params"),
    sa.Column("seed", sa.BigInteger),
    sa.Column("engine_version", sa.Text, nullable=False),
    sa.Column("git_sha", sa.String(40), nullable=False),
    sa.Column("lock_hash", sa.String(64), nullable=False),
    sa.Column("status", sa.Text, nullable=False, server_default="queued"),
    sa.Column("confirmatory", sa.Boolean, nullable=False, server_default=sa.false()),
    object_column("result", nullable=True),
    sa.Column("warnings", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
    sa.Column("duration_ms", sa.BigInteger),
    sa.Column("created_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    sa.Column("started_at", sa.DateTime(timezone=True)),
    sa.Column("finished_at", sa.DateTime(timezone=True)),
    created_at(),
    sa.ForeignKeyConstraint(
        ["plan_version_id", "experiment_id"],
        ["plan_versions.id", "plan_versions.experiment_id"],
        ondelete="CASCADE",
    ),
    sa.ForeignKeyConstraint(
        ["mapping_id", "dataset_version_id"],
        ["column_mappings.id", "column_mappings.dataset_version_id"],
        ondelete="CASCADE",
    ),
    sa.UniqueConstraint("id", "experiment_id"),
    sa.CheckConstraint(
        "run_type IN ('quality', 'frequentist', 'power', 'simulation')", name="type"
    ),
    sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="status"),
    sa.CheckConstraint("seed >= 0", name="seed_nonnegative"),
    sa.CheckConstraint("duration_ms >= 0", name="duration_nonnegative"),
    sha_check("lock_hash"),
    sa.CheckConstraint("git_sha ~ '^[0-9a-f]{7,40}$'", name="git_sha_hex"),
    sa.CheckConstraint("jsonb_typeof(params) = 'object'", name="params_object"),
    sa.CheckConstraint("jsonb_typeof(result) = 'object'", name="result_object"),
    sa.CheckConstraint("jsonb_typeof(warnings) = 'array'", name="warnings_array"),
    sa.CheckConstraint(
        "NOT confirmatory OR coalesce((status = 'succeeded' AND run_type = 'frequentist' "
        "AND result IS NOT NULL "
        "AND result->>'confirmatory' = 'true' "
        "AND result->'quality'->>'overall_status' = 'valid'), false)",
        name="confirmatory_safe",
    ),
)

quality_reports = sa.Table(
    "quality_reports",
    metadata,
    identity(),
    sa.Column(
        "run_id",
        sa.Uuid,
        sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    ),
    sa.Column("overall_status", sa.Text, nullable=False),
    sa.Column("checks", JSONB, nullable=False),
    created_at(),
    sa.CheckConstraint(
        "overall_status IN ('valid', 'warning', 'invalid', 'insufficient_information')",
        name="status",
    ),
    sa.CheckConstraint("jsonb_typeof(checks) = 'array'", name="checks_array"),
)

artifacts = sa.Table(
    "artifacts",
    metadata,
    identity(),
    sa.Column(
        "run_id",
        sa.Uuid,
        sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("kind", sa.Text, nullable=False),
    sa.Column("storage_uri", sa.Text, nullable=False),
    sa.Column("sha256", sa.String(64), nullable=False),
    created_at(),
    sha_check("sha256"),
)

decisions = sa.Table(
    "decisions",
    metadata,
    identity(),
    sa.Column(
        "experiment_id",
        sa.Uuid,
        sa.ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    sa.Column("run_id", sa.Uuid, nullable=False),
    sa.Column("decision", sa.Text, nullable=False),
    sa.Column("rationale", sa.Text, nullable=False),
    sa.Column("policy_version", sa.Text, nullable=False, server_default="legacy-unverified"),
    object_column("evidence"),
    sa.Column("decided_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    created_at(),
    sa.ForeignKeyConstraint(
        ["run_id", "experiment_id"],
        ["analysis_runs.id", "analysis_runs.experiment_id"],
        ondelete="CASCADE",
    ),
    sa.CheckConstraint(
        "decision IN ('ship', 'do_not_ship', 'iterate', 'inconclusive', 'invalid_experiment')",
        name="decision",
    ),
    sa.CheckConstraint("length(btrim(rationale)) > 0", name="rationale_required"),
    sa.CheckConstraint("jsonb_typeof(evidence) = 'object'", name="evidence_object"),
)

audit_log = sa.Table(
    "audit_log",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    # Historical identifiers deliberately have no FK: deletion cannot rewrite audit rows.
    sa.Column("actor_id", sa.Uuid),
    sa.Column("entity", sa.Text, nullable=False),
    sa.Column("entity_id", sa.Uuid, nullable=False),
    sa.Column("action", sa.Text, nullable=False),
    object_column("before", nullable=True),
    object_column("after", nullable=True),
    sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.CheckConstraint("jsonb_typeof(\"before\") = 'object'", name="before_object"),
    sa.CheckConstraint("jsonb_typeof(\"after\") = 'object'", name="after_object"),
)
sa.Index("ix_audit_log_entity", audit_log.c.entity, audit_log.c.entity_id, audit_log.c.at)

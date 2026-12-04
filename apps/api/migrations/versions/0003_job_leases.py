"""Fence worker attempts and index stale leases.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("lease_token", sa.Uuid(), nullable=True))
    op.add_column("jobs", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    # No worker existed before this revision. Requeue any manually marked running
    # rows instead of inventing an active lease; linked in-flight runs follow them.
    op.execute("""
        UPDATE analysis_runs SET status = 'queued', started_at = NULL, finished_at = NULL,
            result = NULL, duration_ms = NULL, confirmatory = false
        WHERE job_id IN (SELECT id FROM jobs WHERE status = 'running') AND status = 'running'
    """)
    op.execute("""
        UPDATE jobs SET status = 'queued', started_at = NULL, heartbeat_at = NULL,
            finished_at = NULL WHERE status = 'running'
    """)
    op.create_check_constraint(
        op.f("ck_jobs_lease_state"),
        "jobs",
        "(status = 'running' AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL) "
        "OR (status <> 'running' AND lease_token IS NULL AND lease_expires_at IS NULL)",
    )
    op.create_index(
        "ix_jobs_recovery",
        "jobs",
        ["lease_expires_at"],
        postgresql_where=sa.text("status = 'running'"),
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_recovery", table_name="jobs")
    op.drop_constraint(op.f("ck_jobs_lease_state"), "jobs", type_="check")
    op.drop_column("jobs", "lease_expires_at")
    op.drop_column("jobs", "lease_token")

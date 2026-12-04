"""Protect locked plans and append-only audit; grant the runtime group role.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | None = None
depends_on: str | None = None

_RUNTIME_TABLES = (
    "users",
    "datasets",
    "dataset_versions",
    "column_mappings",
    "experiments",
    "plan_versions",
    "jobs",
    "analysis_runs",
    "quality_reports",
    "artifacts",
    "decisions",
)


def upgrade() -> None:
    # Cluster roles are deliberately provisioned separately from database migrations.
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'experimentlab_app') THEN
                RAISE EXCEPTION 'Run apps/api/sql/bootstrap_roles.sql before upgrading';
            END IF;
            IF EXISTS (
                SELECT FROM pg_roles WHERE rolname = 'experimentlab_app'
                  AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
                       OR rolreplication OR rolbypassrls)
            ) OR EXISTS (
                SELECT FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member
                WHERE r.rolname = 'experimentlab_app'
            ) THEN
                RAISE EXCEPTION 'experimentlab_app must be a restricted NOLOGIN role';
            END IF;
        END $$
    """)
    op.execute("""
        CREATE FUNCTION public.reject_locked_plan_update() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            IF OLD.locked_at IS NOT NULL THEN
                RAISE EXCEPTION 'Locked plan versions cannot be updated'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER locked_plan_immutable BEFORE UPDATE ON public.plan_versions
        FOR EACH ROW EXECUTE FUNCTION public.reject_locked_plan_update()
    """)
    op.execute("""
        CREATE FUNCTION public.reject_audit_mutation() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog AS $$
        BEGIN
            RAISE EXCEPTION 'Audit log is append-only' USING ERRCODE = '23514';
        END $$
    """)
    # Statement-level enforcement also rejects empty-table DELETE/TRUNCATE.
    op.execute("""
        CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON public.audit_log
        FOR EACH STATEMENT EXECUTE FUNCTION public.reject_audit_mutation()
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO experimentlab_app")
    for table in _RUNTIME_TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON public.{table} TO experimentlab_app")
    op.execute("REVOKE ALL ON public.audit_log FROM PUBLIC, experimentlab_app")
    op.execute("GRANT SELECT, INSERT ON public.audit_log TO experimentlab_app")
    op.execute("GRANT USAGE, SELECT ON SEQUENCE public.audit_log_id_seq TO experimentlab_app")


def downgrade() -> None:
    op.execute("REVOKE ALL ON SEQUENCE public.audit_log_id_seq FROM experimentlab_app")
    op.execute("REVOKE ALL ON public.audit_log FROM experimentlab_app")
    for table in _RUNTIME_TABLES:
        op.execute(f"REVOKE ALL ON public.{table} FROM experimentlab_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM experimentlab_app")
    op.execute("DROP TRIGGER audit_append_only ON public.audit_log")
    op.execute("DROP FUNCTION public.reject_audit_mutation()")
    op.execute("DROP TRIGGER locked_plan_immutable ON public.plan_versions")
    op.execute("DROP FUNCTION public.reject_locked_plan_update()")

"""Require a completed valid analysis for confirmation and ship safety.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SAFE = """status = 'succeeded' AND run_type = 'frequentist' AND result IS NOT NULL
AND result->>'confirmatory' = 'true' AND result->'quality'->>'overall_status' = 'valid'"""


def upgrade() -> None:
    op.execute(
        "UPDATE analysis_runs SET confirmatory = false WHERE confirmatory "
        f"AND NOT coalesce(({SAFE}), false)"
    )
    op.create_check_constraint(
        op.f("ck_analysis_runs_confirmatory_safe"),
        "analysis_runs",
        f"NOT confirmatory OR coalesce(({SAFE}), false)",
    )
    op.execute("""
    CREATE FUNCTION enforce_ship_run_safety() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.decision = 'ship' AND NOT EXISTS (
        SELECT 1 FROM analysis_runs r WHERE r.id = NEW.run_id
          AND r.experiment_id = NEW.experiment_id AND r.created_by = NEW.decided_by
          AND r.status = 'succeeded' AND r.run_type = 'frequentist' AND r.confirmatory
          AND r.result->>'confirmatory' = 'true'
          AND r.result->'quality'->>'overall_status' = 'valid'
      ) THEN
        RAISE EXCEPTION 'Unsafe ship decision blocked';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER decisions_ship_safety BEFORE INSERT OR UPDATE ON decisions
      FOR EACH ROW EXECUTE FUNCTION enforce_ship_run_safety();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER decisions_ship_safety ON decisions")
    op.execute("DROP FUNCTION enforce_ship_run_safety()")
    op.drop_constraint(op.f("ck_analysis_runs_confirmatory_safe"), "analysis_runs", type_="check")

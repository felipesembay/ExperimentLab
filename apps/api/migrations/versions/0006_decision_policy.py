"""Versioned decision evidence and conservative additive ship guards.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SHIP_FUNCTION = """
CREATE OR REPLACE FUNCTION enforce_ship_run_safety() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  r analysis_runs%ROWTYPE; p jsonb; c jsonb; metric jsonb;
  primary_treatment text; count_matches integer; bound numeric; threshold numeric;
BEGIN
  IF NEW.decision <> 'ship' THEN RETURN NEW; END IF;
  SELECT * INTO r FROM analysis_runs WHERE id=NEW.run_id AND experiment_id=NEW.experiment_id;
  IF NOT FOUND OR NOT coalesce(r.status='succeeded' AND r.run_type='frequentist'
      AND r.confirmatory AND r.created_by=NEW.decided_by
      AND r.result->>'confirmatory'='true' AND r.result->'quality'->>'overall_status'='valid'
      AND r.result->'not_confirmatory_reasons'='[]'::jsonb
      AND r.result->>'classification'<>'observational'
      AND NEW.policy_version='mvp-1.0' AND NEW.evidence->>'policy_version'='mvp-1.0'
      AND NEW.evidence->>'recommendation'='ship' AND NEW.evidence->>'run_id'=r.id::text
      AND NEW.evidence->>'input_hash'=r.params->>'input_hash', false)
  THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  p := r.params->'plan';
  IF jsonb_array_length(p->'arms')<>2 OR NOT EXISTS (
      SELECT 1 FROM plan_versions pv JOIN experiments e ON e.id=pv.experiment_id
      WHERE pv.id=r.plan_version_id AND pv.locked_at IS NOT NULL
        AND pv.content_hash=r.params->>'plan_hash' AND e.status<>'archived'
        AND pv.version=(SELECT max(v.version) FROM plan_versions v WHERE v.experiment_id=e.id)
  ) THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  SELECT count(*), jsonb_agg(value)->0 INTO count_matches,c
    FROM jsonb_array_elements(r.result->'comparisons') WHERE value->>'role'='primary';
  IF count_matches<>1 THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  primary_treatment := c->>'treatment';
  metric := p->'primary_metric'; threshold := (p->'mde'->>'value')::numeric;
  IF p->'mde'->>'type'='relative' THEN threshold := threshold*(p->>'baseline')::numeric; END IF;
  IF threshold IS NULL OR threshold<=0 OR c->'result'->'method'->>'id'
      NOT IN ('two_proportion_ztest','welch_t','student_t')
      OR NOT coalesce((c#>>'{result,extra,adjusted_p_value}')::numeric
         <=(p->>'alpha')::numeric,false)
  THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  IF metric->>'direction'='decrease' THEN
      bound := -(c#>>'{result,confidence_interval,upper}')::numeric;
  ELSE bound := (c#>>'{result,confidence_interval,lower}')::numeric; END IF;
  IF bound IS NULL OR bound<threshold OR NOT coalesce(
      (c#>>'{result,confidence_interval,level}')::numeric+0.000000000001>=1-(p->>'alpha')::numeric,false)
  THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  FOR metric IN SELECT value FROM jsonb_array_elements(p->'guardrail_metrics') LOOP
    SELECT count(*), jsonb_agg(value)->0 INTO count_matches,c
      FROM jsonb_array_elements(r.result->'comparisons')
      WHERE value->>'role'='guardrail' AND value->>'metric_key'=metric->>'key'
        AND value->>'treatment'=primary_treatment;
    threshold := (metric->>'tolerance')::numeric;
    IF count_matches<>1 OR threshold IS NULL OR threshold<0
        OR c->'result'->'method'->>'id' NOT IN ('two_proportion_ztest','welch_t','student_t')
    THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
    IF metric->>'direction'='decrease' THEN
      bound := -(c#>>'{result,confidence_interval,upper}')::numeric;
    ELSE bound := (c#>>'{result,confidence_interval,lower}')::numeric; END IF;
    IF bound IS NULL OR bound < -threshold OR NOT coalesce(
        (c#>>'{result,confidence_interval,level}')::numeric+0.000000000001>=1-(p->>'alpha')::numeric,false)
    THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
  END LOOP;
  RETURN NEW;
END $$;
"""


def upgrade() -> None:
    op.add_column(
        "decisions",
        sa.Column("policy_version", sa.Text(), nullable=False, server_default="legacy-unverified"),
    )
    op.add_column(
        "decisions",
        sa.Column(
            "evidence", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
    )
    op.create_check_constraint(
        op.f("ck_decisions_evidence_object"), "decisions", "jsonb_typeof(evidence) = 'object'"
    )
    op.execute(SHIP_FUNCTION)


def downgrade() -> None:
    op.execute("""CREATE OR REPLACE FUNCTION enforce_ship_run_safety()
    RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.decision = 'ship' AND NOT EXISTS (
        SELECT 1 FROM analysis_runs r WHERE r.id = NEW.run_id
          AND r.experiment_id = NEW.experiment_id AND r.created_by = NEW.decided_by
          AND r.status = 'succeeded' AND r.run_type = 'frequentist' AND r.confirmatory
          AND r.result->>'confirmatory' = 'true'
          AND r.result->'quality'->>'overall_status' = 'valid'
      ) THEN RAISE EXCEPTION 'Unsafe ship decision blocked'; END IF;
      RETURN NEW;
    END $$;""")
    op.drop_constraint(op.f("ck_decisions_evidence_object"), "decisions", type_="check")
    op.drop_column("decisions", "evidence")
    op.drop_column("decisions", "policy_version")

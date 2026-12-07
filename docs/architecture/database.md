# PostgreSQL schema and migrations (T2.2)

Implemented on 2026-12-04. The logical model is in [overview §5](overview.md).
SQLAlchemy 2 Core metadata lives in `apps/api/src/experimentlab_api/db/schema.py`;
Alembic revisions contain frozen DDL and never import current metadata to create
or drop tables. PostgreSQL 16 is required for the test environment; SQLite is not
a substitute for JSONB, triggers, privileges or foreign-key tests.

Migration0005 (T2.9) adds a confirmation-safety CHECK and a ship-decision safety
trigger; unsafe legacy true flags are reset, without inventing statistical results.
See [analysis-runs.md](analysis-runs.md) for fenced quality/report publication and
remaining T2.10 decision-policy scope.

## Schema decisions

The twelve original application tables implement users, datasets and versions, column mappings,
experiments and plan versions, jobs, analysis runs, quality reports, artifacts,
decisions and audit. UUID defaults use PostgreSQL's built-in `gen_random_uuid()`;
timestamps are timezone-aware. Named checks validate states, JSON container types,
nonnegative sizes/durations/seeds and lowercase hexadecimal checksums. Dataset and
plan version numbers are positive and unique per parent. Uploaded data requires
an owner; an ownerless dataset must be public. Synthetic source/classification
labels must agree.

Composite foreign keys ensure a run's plan belongs to its experiment, its mapping
belongs to its dataset version, and a decision refers to a run of the same
experiment. Owner/query authorization is implemented by the [T2.3 repositories](repositories.md);
session authentication is implemented by [T2.6](authentication.md). The runtime database role is shared
and does not provide row-level tenant isolation.

Migration 0004 adds two trusted authentication tables: `auth_sessions` (opaque
cookie digests, nullable pre-auth user, absolute/idle timestamps, user-delete
cascade) and `auth_rate_limits` (HMAC keys, atomic fixed-window counters). Runtime
CRUD grants are explicit; neither table is exposed via generic repositories.
Passwords remain private fields in `users`. See [authentication.md](authentication.md).

Fields made explicit beyond the abbreviated ER diagram:

- `analysis_runs.mapping_id`, unique optional `job_id`, created/started/finished
  timestamps; dataset format fixed to Parquet; creation timestamps on metadata.
- Job owner, max attempts, heartbeat and timeout fields from ADR-0005, plus a
  partial queue index ordered by run-after/creation for queued jobs. T2.4 adds
  token/expiration fencing, a running-lease index and a state/lease consistency
  constraint in migration 0003. Worker/retry semantics: [jobs.md](jobs.md).
- Draft plans may lack a content hash; locking requires one. Any update to a row
  already locked, including unlocking or changing its hash, is rejected by a
  trigger. Versions after the first require a nonblank change reason.

The service layer will validate full `ExperimentPlan`/result contracts, compute
canonical hashes and apply decision rules (T2.9/T2.10). This schema does not claim
that a syntactically valid content hash matches the plan or that a `ship` decision
meets statistical criteria. Seeds use nonnegative signed bigint as in the ER;
larger Python integer seeds must be rejected by future run request validation.

Owned metadata cascades on account/experiment/dataset deletion. Plan immutability
protects updates, as specified in architecture §5; it does not prohibit deliberate
lifecycle deletion. These destructive operations must be actor-scoped by future
repositories. Audit identifiers intentionally have no FK to deleted entities;
audit stays append-only after deletion. Future audit services must store minimal
non-sensitive evidence, excluding email, passwords, tokens and dataset rows;
retention and account deletion endpoints remain future work.

## Roles and migrations

Use a dedicated database and schema owner for migration operations. As a cluster
role administrator, bootstrap once:

```bash
psql "$MIGRATION_PSQL_URL" -v ON_ERROR_STOP=1 -f apps/api/sql/bootstrap_roles.sql
```

`MIGRATION_PSQL_URL` is a libpq URL (`postgresql://…`), supplied locally. The script
creates `experimentlab_app`, a NOLOGIN group with no superuser, CREATEDB,
CREATEROLE, replication, BYPASSRLS or inherited role memberships. An existing
privileged role causes an error; it is never silently downgraded. The migration
also checks the role before granting permissions. Role creation is outside
Alembic because roles are cluster-wide and may require a different administrator.

Run from the repository root with a separately supplied migration owner URL:

```bash
# Set DATABASE_URL=postgresql+psycopg://… using migration-owner credentials locally.
uv run alembic upgrade head
uv run alembic current
uv run alembic check
uv run alembic upgrade head --sql       # render SQL without connecting
```

`DATABASE_URL` is required; no database is opened on HTTP startup and no migrations
run automatically. Invalid drivers or missing database names fail explicitly.
URLs are stored as secret settings and parameter logging is disabled. Alembic
accepts the URL directly rather than through INI interpolation, preserving `%` in
passwords. Load `.env` explicitly with `uv run --env-file .env …` if needed.

Revision `0001` creates the schema; `0002` creates trigger functions and grants:

| Role | Permissions |
|---|---|
| Migration owner | Owns tables/functions, applies migrations; never used by API/worker |
| `experimentlab_app` | USAGE on public; SELECT/INSERT/UPDATE/DELETE on metadata except audit |
| `experimentlab_app` on audit | SELECT/INSERT only; USAGE/SELECT on its identity sequence |

An administrator must separately create a restricted runtime LOGIN with a secret
password and grant it membership in `experimentlab_app`. Do not grant that login
membership in the owner or any privileged group. PostgreSQL 16's standard public
schema privileges are assumed: runtime logins must not have CREATE on public.
No credentials or LOGIN passwords are created by these scripts.

Audit UPDATE/DELETE/TRUNCATE are denied by role permissions, with an additional
statement trigger rejecting mutations even from the table owner. Administrative
DDL can bypass triggers; superusers and migration owners are trusted operators,
not application identities. Downgrade removes only this schema's objects/grants,
in reverse order. The NOLOGIN role remains because its lifecycle is cluster-wide.
Downgrades delete application data and are for disposable validation databases;
never run them on a populated database without owner authorization and a backup.

## Testing and local setup

CI starts a PostgreSQL 16 service. Locally, use a disposable cluster (no existing
application databases) and set `TEST_DATABASE_URL` to a psycopg administrator URL.
The administrator needs CREATEDB and CREATEROLE (and role administration rights
for the role safety test). Tests create UUID-named databases, bootstrap the group
role, migrate, and drop only databases they created, including on failure. No
tables are changed in the database named by `TEST_DATABASE_URL`. The test-only
role safety case temporarily sets CREATEDB inside a transaction and rolls it back.
Run this suite serially against its own cluster.

```bash
# Example local test service; no persistent data volume.
docker run --detach --rm --name experimentlab-postgres-test \
  --publish 127.0.0.1:5432:5432 \
  --env POSTGRES_USER=experimentlab_migrator \
  --env POSTGRES_PASSWORD=local-test-only \
  --env POSTGRES_DB=experimentlab_test postgres:16
# Export the test-only URL from .env.example, then:
make test-db
make check
docker stop experimentlab-postgres-test
```

Missing `TEST_DATABASE_URL` or an unavailable database fails the suite; migration
tests are never silently skipped. Tests cover upgrade/downgrade/re-upgrade,
metadata parity (`alembic check`), constraints, actual SQL under the runtime role,
locked-plan updates, audit mutations, cross-entity references and account cascades.
All fixture metadata is labelled synthetic. No raw dataset is loaded.

Dependencies are confined to the API workspace member: SQLAlchemy 2 (schema and
future repositories), Alembic (versioned DDL) and psycopg with binary wheels
(PostgreSQL driver without a system compiler). Synchronous transactions are the
MVP choice: FastAPI's synchronous services can use its thread pool and the worker
will use a separate process. Async I/O is not needed for the planned throughput.

Sources: [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html),
[SQLAlchemy constraints](https://docs.sqlalchemy.org/en/20/core/constraints.html),
[PostgreSQL GRANT](https://www.postgresql.org/docs/16/sql-grant.html),
[PostgreSQL triggers](https://www.postgresql.org/docs/16/plpgsql-trigger.html).

Alembic 0006 adds versioned decision policy/evidence and strengthens the ship
guard with primary MDE, guardrail clearance and latest locked-plan checks.
See [experiments.md](experiments.md) for lifecycle semantics and migration defaults.

## Public managed database (T2.20)

Local/CI verification remains PostgreSQL16. The Vercel-managed Neon Free resource
uses its current default PostgreSQL18.7; all six Alembic migrations and verified
TLS/runtime-role restriction checks passed on the actual fresh project. The
runtime LOGIN was created with SQL, not the administrative-role API. Its only
membership is experimentlab_app; schema CREATE and audit UPDATE/DELETE are denied.
Owner connection credentials are isolated from API/worker. See deployment.md and
HANDOFF.md for actual resources, deployed smoke evidence and limitations.

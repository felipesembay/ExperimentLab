# Handoff

Last update: 2026-12-04 · Agent: Codex

## Current handoff — Phase 2 / T2.3 (2026-12-04)

Owner requested T2.3; dependency T2.2 is DONE. Re-read continuity, TASKS,
PROJECT_SPEC, architecture/database docs and relevant ADRs. Started from a clean
working tree after the previous GitHub publication. No commit or push this turn.

### Delivered
- `experimentlab_api.repositories`: immutable explicit `Actor`, repositories for
  all twelve metadata resources, and a shared caller-owned transaction facade.
- All SELECT/UPDATE/DELETE statements apply recursive ownership scope. INSERT
  uses one INSERT-SELECT with active actor and scoped parent/composite-FK checks.
  Automatic owner/creator/decision/audit identities; field allowlists reject
  ownership, relationship and provenance identity reassignment.
- Own profile only (never selects password hashes), bounded/paged filtered lists,
  public dataset/version/mapping read-only access, private runs using public
  inputs, no anonymous private access, no admin actor or global user lookup.
- Soft-deleted/nonexistent actors lose private access; pre-existing inconsistent
  cross-owner run references are hidden. Audit reads require active ownership of
  the referenced entity; logical entity filters remain scoped.
- `ResourceNotFoundError` mapped to generic RFC 9457 404; test-only HTTP adapters
  prove missing/foreign GET/PATCH/DELETE match. No unauthenticated production
  endpoints were added before T2.6.
- Repositories do not commit/roll back; services own atomic use-case transactions.
  Parent lifecycle deletes follow T2.2 cascades; locked-plan/audit DB protections
  remain. Full workflows, JSON contracts, hashes and statistical rules remain
  service responsibilities in T2.9/T2.10; job payloads require worker validation.
- Docs: repositories.md plus linked database/architecture/READMEs, task/state,
  roadmap/changelog. No core/statistical changes, dependency additions, lockfile
  edits or schema migrations. Existing CI automatically discovers the new tests.

### Verification evidence
- Disposable Docker `postgres:16`, `experimentlab-t23-postgres`, random loopback
  port 32769, no host volumes. Test fixtures create/drop UUID-named databases;
  all isolation tests use `SET LOCAL ROLE experimentlab_app` with synthetic metadata.
- Initial focused isolation run: 56 passed; final expanded suite includes 59 tests
  (HTTP mutations and same-owner composite-reference mismatches added in review).
- `TEST_DATABASE_URL=<disposable local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → lint/format clean (116 files), mypy strict clean (52 source files), 3 import
  contracts kept; 256 unit/reference/API/PostgreSQL tests passed (18 MC deselected,
  core coverage rounded 99 %); API gate 98 passed; fast MC 9 passed (20.35 s).
- After final scoped audit entity-filter support, same environment `make test-api`
  → 98 passed, 97.06 % API coverage; repository module rounded 96 %. Lint/mypy
  rerun clean. No statistical code changed, so full Monte Carlo rerun unnecessary.
- First full gate stopped on formatting of the new Markdown Python example;
  formatted the example and reran successfully. No ignored failures or skipped tests.
- Existing upstream Starlette HTTPX deprecation warning retained.
- `git diff --exit-code -- packages/core apps/api/src/experimentlab_api/db apps/api/migrations uv.lock apps/api/pyproject.toml`
  → unchanged. `git diff --check` clean.
- Disposable PostgreSQL container stopped/auto-removed after verification.

### Next task and integration limits
T2.4: PostgreSQL queue + worker (ADR-0005), transactional claims, timeouts,
heartbeats, retries, restart/concurrency tests. T2.6 must derive Actor from trusted
sessions; never use client-supplied owner IDs. User-facing services must use these
repositories; the shared DB role has no RLS. Auth account bootstrap and public
catalog ingestion are separate trusted paths, not repository admin bypasses.
No new production endpoints, commits, pushes or deployment this turn. Preserve
owner's existing GitHub author configuration and no-AI-coauthor preference.

## GitHub publication and author correction (2026-12-04)

Owner authorized committing/pushing T2.1–T2.2, correcting the initial commit's Git
identity and removing Claude's coauthor trailer. GitHub authentication was already
`felipesembay`; only the repository-local Git author configuration needed changing.

- Repository-local author/committer: Felipe Sembay,
  `34893464+felipesembay@users.noreply.github.com`. Global Git configuration unchanged.
- Owner preference: commits under their GitHub identity, without AI coauthor trailers.
- Initial commit `6a81634` rewritten as `266dd89`; its file tree is identical
  (`git diff --exit-code` verified), original author timestamp preserved, Claude
  trailer removed. Original retained only in local `refs/backup/pre-github-author-fix`.
- Phase 2 published as `6a19278` (`feat(api): add API skeleton and PostgreSQL migrations`).
  Staged file review and `git diff --cached --check` passed. No raw data or real
  credentials added. Numerical code/test evidence unchanged from T2.2 below.
- `git push --force-with-lease=refs/heads/main:6a816341826ab9d09558b6cb9e715a8d8cca9e5b origin main:main`
  succeeded. Explicit lease protected against unexpected remote changes.
- GitHub commit API verified both `author.login` and `committer.login` are
  `felipesembay` on both commits. `main` messages contain no Co-Authored-By trailer.
- GitHub Actions run 47261688222 on `6a19278`: success (engine job 1m15s; lint,
  types, import contracts, unit/reference, fast MC, API/PostgreSQL coverage all passed).
  https://github.com/felipesembay/ExperimentLab/actions/runs/47261688222
- Only main was pushed; backup ref stays local. No deployment. Next development
  task remains T2.3; the earlier no-push statements below describe prior sessions.

## Implementation handoff — Phase 2 / T2.2 (2026-12-04)

Owner explicitly authorized T2.2. Dependency T2.1 is DONE. Re-read continuity,
TASKS, PROJECT_SPEC, architecture, relevant storage/queue/auth ADRs and AGENTS.
Preserved all pre-existing T2.1 and Claude continuity edits. No commits or pushes.

### Delivered
- SQLAlchemy 2 Core metadata for the twelve architecture §5 tables, UUID defaults,
  JSONB, timezone-aware timestamps, states/checks, unique versions, reference/owner
  indexes and composite FKs (run↔plan↔experiment, run↔mapping↔dataset, decision↔run).
- Explicit job owner, attempts/heartbeat/timeout and partial queue index (ADR-0005);
  run mapping/job linkage and provenance times. Worker logic remains T2.4.
- Frozen Alembic 0001 schema and 0002 locked-plan/audit protections, reversible DDL,
  offline SQL generation and strict, secret database URL configuration. No database
  connection or migration runs automatically on HTTP startup.
- Cluster-level NOLOGIN `experimentlab_app` bootstrap (separate admin operation),
  migration-owner/runtime separation, audit SELECT/INSERT-only permissions and
  UPDATE/DELETE/TRUNCATE trigger; runtime cannot disable triggers or create tables.
- Immutable locked-plan updates (including unlock) and mandatory later-version
  reason; lifecycle deletions cascade as required by the privacy specification.
  Audit identifiers deliberately have no FK so deletion does not rewrite audit.
- Sync SQLAlchemy/psycopg selected for T2.3; dependencies confined to API member:
  SQLAlchemy, Alembic, psycopg[binary]. Engine import contract also forbids psycopg
  and Alembic. Existing locked dependency versions preserved.
- CI PostgreSQL 16 service; `make test-db` and `make db-upgrade`; API coverage gate
  includes DB tests. `TEST_DATABASE_URL` required, no silent skips. Test fixtures
  create/drop only UUID-named databases on a dedicated disposable cluster.
- Setup, schema decisions, privileges, limitations and references documented in
  docs/architecture/database.md, linked from architecture/READMEs and .env.example.

### Verification evidence
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv sync`: added Alembic 1.20.1,
  SQLAlchemy 2.0.58, psycopg/psycopg-binary 3.3.9 and their transitive dependencies.
- Docker `postgres:16` temporary container `experimentlab-t22-postgres`, no host
  volume, random loopback port 32768. No external database or infrastructure used.
- `TEST_DATABASE_URL=<temporary local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → ruff lint/format clean (112 files), strict mypy 50 source files clean, 3 import
  contracts kept; 197 tests passed (18 MC deselected), core coverage rounded 99 %;
  API gate 39 passed (98.60 %); fast MC 9 passed (206 deselected, 23.13 s).
- Of the above, 25 PostgreSQL tests verify upgrade/downgrade/re-upgrade, metadata
  parity + `alembic check`, trigger/privilege enforcement under owner/runtime,
  FK mismatches, constraints, account deletion cascades and role bootstrap safety.
  Five additional configuration tests verify required URL/driver and secret handling.
- `DATABASE_URL=<temporary local owner URL> uv run --frozen python` invoked actual
  Alembic CLI `upgrade head`, `current`, `check`, `downgrade base`, `upgrade head`
  → all passed; current = 0002; no new upgrade operations detected.
- `uv run --frozen alembic upgrade head --sql` and `downgrade head:base --sql`
  → passed; generated SQL under /tmp only.
- Import contracts rerun after adding psycopg/Alembic to forbidden core imports:
  3 kept. Lock comparison: all previously locked versions preserved, core unchanged.
- Existing upstream Starlette HTTPX deprecation warning retained; no ignored errors
  or skipped DB tests. Tests used approved local socket/Docker access.
- Temporary PostgreSQL container stopped/auto-removed after validation.

### Next task and limits
T2.3: actor-scoped repositories with cross-user 404 tests. Schema/roles provide
integrity, not tenant authorization (no RLS). Services must validate complete JSON
contracts, canonical plan hashes and statistical decision rules in T2.9/T2.10.
Runtime LOGIN provisioning remains operator-owned; never use the migration owner
for API/worker. No worker, auth/session implementation or endpoints added here.
No deployment, commit, push or remote CI run. Standard tests now need the disposable
PostgreSQL setup in docs/architecture/database.md.

## Previous handoff — Phase 2 / T2.1 (2026-12-04)

Owner explicitly requested starting Phase 2 after reviewing Claude's reports.
All M1 prerequisites are DONE; Phase 2 start is authorized. Read all repository
Markdown planning, method, ADR, reference and validation documents and the attached
reports. Preserved pre-existing uncommitted continuity edits from Claude.

### Delivered
- `apps/api`: FastAPI factory, validated environment settings, health/version,
  OpenAPI/Swagger under `/api/v1`, RFC 9457 errors, UUID request context, structured
  JSON logs with an allowlist that excludes request values and exception messages.
- Separate API workspace member; core package and numerical dependencies unchanged.
  FastAPI, uvicorn, pydantic-settings and structlog implement T2.1; HTTPX is test-only.
- Workspace test discovery and strict mypy cover the API. `make api`, `make test-api`,
  API coverage gate ≥ 80 % in local checks and the existing CI workflow.
- API README documents operation, configuration, logs, errors and dependency rationale.

### Verification evidence
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv sync`: installed/locked 15 added packages;
  no existing package versions changed.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`: ruff lint/format clean (102
  Python files), mypy strict clean (47 source files), 3 import contracts kept;
  167 tests passed, 18 MC deselected (core coverage rounded to 99 %); separate API
  gate 9 passed, 97.96 % coverage; fast Monte Carlo 9 passed, 176 deselected (23.04 s).
- `uv run --frozen python` temporary subprocess smoke: actual uvicorn server on
  loopback served `/api/v1/health` and `/api/v1/openapi.json`; assertions passed;
  server terminated in `finally`.
- Initial dependency install failed on sandbox DNS; retried successfully with approved
  network access. Initial sandbox TestClient invocation hung and was interrupted;
  approved execution outside socket restrictions passed. No tests skipped or hidden.
- One upstream Starlette warning: HTTPX TestClient support deprecated in favor of
  HTTPX2. Compatibility still works with locked versions; warning remains visible.

### Next task
T2.2: PostgreSQL 16 schema and Alembic migrations per architecture §5, locked-plan
immutability trigger and append-only audit permissions. Test upgrade/downgrade
against real PostgreSQL. No database, auth, worker, frontend or deployment delivered
in T2.1. No commit, push or deployment performed. Deployment remains separately gated.

## Previous handoff — Phase 1

## Last task executed
Phase 1 — Statistical engine, tasks T1.1–T1.15 and T1.20 (reference verification); MIT license; first commit to public repo.

## Changes made
- `pyproject.toml` (uv workspace root, ruff/mypy/pytest/coverage config, dependency groups `dev`, `pipelines`, `notebooks`), `.python-version`, `uv.lock`, `.importlinter`, `Makefile`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`.
- `packages/core/` — library `experimentlab`: `contracts/`, `power/`, `stats/`, `quality/`, `simulation/`, `interpretation/`, `datasets/`; tests in `packages/core/tests/{unit,reference,montecarlo}`.
- `pipelines/ingestion/ingest_public.py`, `scripts/{export_schemas,run_notebooks,validation_report}.py`.
- `notebooks/_common.py`, `01_marketing_ab.(py|ipynb)`, `02_cookie_cats.(py|ipynb)`.
- `configs/datasets/marketing_ab.yaml`, `cookie_cats.yaml` (source, license, checksums), `*.ingested.json` (provenance).
- `docs/references.md` rewritten with verified bibliographic data (DOIs/ISBNs) and R24–R31 (Wilson, Welch, Woolf, Haldane, Hedges, Mann–Whitney, Hodges–Lehmann, DiCiccio–Efron).
- `LICENSE` (MIT, root and `packages/core/`), `packages/core/pyproject.toml` license field, README license section, `.gitignore` (+ `.import_linter_cache/`).
- Docs: statistics specs (implementation sections), validation-protocol §5 (recorded failures + amendments), catalog, ADR statuses → Accepted, PROJECT_SPEC (new practical category), schemas, validation report.

## Decisions taken
- Added practical-significance category `significant_practical_uncertain` (a test showed "inconclusive" would contradict a significant result). Spec updated.
- `mc_standard_error` optional in `MonteCarloEstimate` (RMSE has no simple MC SE).
- Monte Carlo workers use `forkserver` (fork in multi-threaded parent can deadlock).
- Silver layer never removes rows; quality module reports issues.
- Interpretation: "is likely" removed from frequentist business text (quasi-Bayesian wording).
- Cookie Cats (license Unknown): local only, notebooks print aggregates only.
- Bootstrap warns for |skewness| > 1 with < 1,000 units/arm (from validation evidence).
- Owner decisions 2026-12-04: code license MIT; public repo https://github.com/felipesembay/ExperimentLab; time budget ≥ 4 h/week; T1.20 authorized.
- Unverified subtitles were dropped from references rather than guessed.

## Commands executed (key)
- `uv python install 3.12`, `uv sync`, `uv add …` (pyarrow, kagglehub, jupytext, nbclient, ipykernel, types-PyYAML).
- `uv run --group pipelines python pipelines/ingestion/ingest_public.py marketing_ab|cookie_cats` (anonymous kagglehub download).
- `uv run --group notebooks python scripts/run_notebooks.py`.
- `uv run python scripts/validation_report.py`.
- Reference checks: Crossref REST API, arXiv API, OpenAlex, Open Library, HTTP fetch (no credentials, generic user agent).
- `git remote add origin https://github.com/felipesembay/ExperimentLab.git`, first commit, `git push -u origin main`.

## Test results
- `uv run pytest -m "not mc" --cov --cov-fail-under=95` → 158 passed, 98.78 %.
- `uv run pytest -m mc` → 18 passed in 193 s.
- `make lint typecheck imports` → clean.
- 2026-12-04 `make check` → all green (158 passed, 99 % coverage; 9 fast MC passed).

## Errors found
- Bootstrap BCa under-coverage at n = 200 skewed (validation failure, documented, not hidden).
- Flawed rare-event test design (fixed, documented).
- SciPy `nct.cdf` returns NaN in extreme tails (guarded).
- Editable install built before sources existed (fixed with `uv sync --reinstall-package experimentlab`).

## Pending
- First commit 6a81634 pushed to `main`; GitHub Actions run 47257614844 green (59 s). Annotation: actions/checkout@v4 and astral-sh/setup-uv@v5 target deprecated Node 20 — bump versions in a later task.
- Fast Food dataset license ("Other, specified in description") to read before Phase 3.

## Next steps
1. M1 review with owner.
2. Phase 2 starts with T2.1 (API skeleton) and T2.2 (DB schema) after approval.

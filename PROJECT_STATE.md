# Project State

Last update: 2026-12-04 · Current phase: **2 — API, schema and actor-scoped repositories complete (T2.1–T2.3)**

## Summary
Phase 0 plan approved by the owner on 2026-12-03 (all ADRs Accepted). The `experimentlab` core library is implemented and validated: contracts, power analysis, binary and continuous tests, resampling, multiplicity, data quality/SRM, simulation/Monte Carlo, deterministic EN/pt-BR interpretations, dataset catalog/ingestion. Two public datasets ingested and analysed in notebooks. Phase 2 authorized by the owner on 2026-12-04; FastAPI skeleton, PostgreSQL/Alembic schema and actor-scoped repositories implemented; authentication, worker and frontend pending. Code license MIT (owner decision 2026-12-04). Public GitHub repo: https://github.com/felipesembay/ExperimentLab. Owner time budget: at least 4 h/week.

## Completed (Phase 1)
| Task | Deliverable |
|---|---|
| T1.1 | uv workspace (Python 3.12.13), ruff, mypy strict, pytest/hypothesis, import-linter, Makefile, pre-commit, CI workflow file (not pushed) |
| T1.2 | Pydantic contracts + JSON Schemas in `docs/architecture/schemas/` |
| T1.3 | Power: proportions, means (noncentral t), multi-arm, cluster DEFF, duration, curves |
| T1.4 | z-test (Wald/Newcombe), Fisher, χ², logistic regression, RR/OR, Cohen's h |
| T1.5 | Welch/Student t, Hedges' g, delta-method relative lift, Mann–Whitney + Hodges–Lehmann |
| T1.6 | Bootstrap (BCa/percentile), permutation test |
| T1.7 | Bonferroni, Holm, BH |
| T1.8 | Synthetic generators, reproducible parallel Monte Carlo (forkserver), scenarios (peeking, clustering) |
| T1.9 | Data quality DQ-01…DQ-12, overall status rule |
| T1.10 | Interpretation templates EN + pt-BR with forbidden-phrase tests |
| T1.11 | MC validation suite + report `docs/reports/validation/mc-validation-2026-12-04.md` |
| T1.12–13 | Manifests, checksums, bronze→silver pipeline; Marketing A/B and Cookie Cats ingested |
| T1.14 | Notebooks `notebooks/01_marketing_ab.(py|ipynb)`, `02_cookie_cats.(py|ipynb)` |
| T1.15 | Method docs updated with implementation and validation notes |
| T1.20 | References R01–R22 verified (DOI/ISBN/URL), R24–R31 added — `docs/references.md` |

## In progress / pending
- Phase 1 complete. Owner authorized Phase 2 on 2026-12-04.
- T2.1 DONE: API skeleton with health/version, OpenAPI, settings, structured logs and problem responses.
- T2.2 DONE: PostgreSQL schema, Alembic migrations, locked-plan update trigger and append-only audit role/trigger.
- T2.3 DONE: synchronous SQLAlchemy repositories with mandatory actor, SQL ownership predicates, atomic parent checks and generic cross-user 404 errors.
- T2.4 TODO (next): job queue/worker, timeouts, retries, restart and concurrency tests.

## Results obtained (real data, exploratory — no pre-registered plans)
- Marketing A/B: conversion psa 1.79 % (n = 23,524) vs ad 2.55 % (n = 564,577); difference +0.77 pp (95 % Newcombe CI +0.59 to +0.94 pp), p < 0.0001; relative lift +43 % (CI +30 % to +58 %). Quality: insufficient_information (allocation undocumented).
- Cookie Cats: 1-day retention 44.82 % vs 44.23 % (p = 0.074, Holm 0.074); 7-day retention 19.02 % vs 18.20 %, −0.82 pp (95 % CI −1.33 to −0.31 pp), p = 0.0016 (Holm 0.0031); sum_gamerounds Welch difference −1.16 rounds (95 % CI −3.72 to +1.40), p = 0.38. Quality: insufficient_information.

## Tests executed (2026-12-03)
- `uv run pytest -m "not mc" --cov` → 158 passed, coverage 98.78 %.
- `uv run pytest -m mc` → 18 passed (193 s, 8 workers).
- `ruff check`, `ruff format --check`, `mypy` (strict, 42 files), `lint-imports` (3 contracts kept) → clean.

## CI
- Phase 2 T2.1–T2.2 published to `main` as `6a19278` on owner authorization.
- Initial commit corrected from `6a81634` to `266dd89` (same files, Felipe Sembay
  author/committer, no Claude coauthor trailer). Repository-local Git identity now
  maps to `felipesembay` with GitHub's private noreply email.
- GitHub Actions run 47261688222 on `6a19278`: success (engine job 1m15s; lint,
  types, import contracts, unit/reference, fast MC, API/PostgreSQL coverage all passed).
- Original M1 CI run 47257614844 passed before the metadata-only history correction.

## Known issues / findings
- **Validation failure recorded**: bootstrap BCa coverage for a skewed mean difference at n = 200/arm = 0.924–0.927 (< pre-registered 0.93). Passes at n = 1,000 (0.937). Bootstrap now warns for |skew| > 1 and n < 1,000. Welch remains the default.
- Original rare-event Wald test design was flawed (degenerate intervals); replaced, documented in validation-protocol §5.
- Cookie Cats license is **Unknown** → local use only; publish aggregates only.
- R20 (Holm 1979) has no DOI; issue number not confirmed (JSTOR blocks automated checks). R04 online edition is revised periodically.
- Notebook kernels run over local TCP (nbclient default); acceptable locally.
- Local disk ~86 % full; project data currently 52 MB.

## Next recommended task
1. T2.4: implement queue and worker lifecycle per ADR-0005 (timeouts, retries, restart/concurrency tests).
2. T2.5 storage and T2.6 authentication follow in dependency order; authentication must supply trusted Actor contexts.
3. Continue in dependency order; deployment T2.20 still requires explicit owner authorization.

## Previous verification (T2.1, 2026-12-04)
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`: lint/format clean, strict mypy
  (47 files), 3 import contracts kept; 167 unit/reference/API tests passed (core
  coverage rounded to 99 %); API gate 9 passed (97.96 %); fast MC 9 passed.
- Real uvicorn HTTP smoke: health + OpenAPI passed; temporary loopback server stopped.
- Upstream Starlette warns that its HTTPX TestClient support is deprecated. Tests
  pass; warning retained. No new remote CI run, commit, push or deployment.

## Previous verification (T2.2, 2026-12-04)
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`:
  lint/format clean (112 files), mypy strict clean (50 source files), 3 import
  contracts kept; 197 tests passed (25 real PostgreSQL tests); core coverage
  rounded to 99 %; API suite 39 passed, coverage 98.60 %; fast MC 9 passed (23.13 s).
- Alembic CLI upgrade/current/check/downgrade/re-upgrade passed on the disposable
  database; offline upgrade and downgrade SQL generation passed.
- Runtime role cannot update/delete/truncate audit; locked plan updates rejected
  under owner and runtime roles. Metadata parity and lifecycle cascades verified.
- PostgreSQL test container stopped/removed after verification. Tests now require
  `TEST_DATABASE_URL`; missing configuration fails explicitly (no skipped DB tests).
- No core code changes, no upgrades to existing locked dependency versions, no commit,
  push, deployment or remote CI run. See docs/architecture/database.md.

Publication update: T2.1/T2.2 are now committed and pushed; no deployment.

## Latest verification (T2.3, 2026-12-04)
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`:
  ruff lint/format clean (116 files), strict mypy clean (52 source files), 3 import
  contracts kept; 256 tests passed (18 MC deselected, core coverage rounded 99 %);
  API/DB 98 passed; fast MC 9 passed (20.35 s).
- After final audit filter support: same environment `make test-api` → 98 passed,
  API coverage 97.06 % (repository module rounded 96 %); lint/types clean.
- 59 new isolation tests cover all twelve resources under the runtime role,
  cross-user mutations and references, public/anonymous access, soft deletion,
  rollback and matching HTTP GET/PATCH/DELETE 404 responses for missing/foreign IDs.
- No schema/migration, core, lockfile or dependency changes. Test PostgreSQL
  container stopped/removed. T2.3 is local; no commit, push or deployment this turn.
- Repository rules and integration boundaries: docs/architecture/repositories.md.

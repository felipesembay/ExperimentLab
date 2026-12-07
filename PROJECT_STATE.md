# Project State

Last update: 2026-12-07 · Current phase: **3 — advanced experimentation. T3.0 planning and T3.1 omnibus engine completed locally; current focus: owner-requested UX comparison. Phase2 complete and deployed.**

## Summary
Phase 0 plan approved by the owner on 2026-12-03 (all ADRs Accepted). The `experimentlab` core library is implemented and validated: contracts, power analysis, binary and continuous tests, resampling, multiplicity, data quality/SRM, simulation/Monte Carlo, deterministic EN/pt-BR interpretations, dataset catalog/ingestion. Two public datasets ingested and analysed in notebooks. Phase 2 authorized by the owner on 2026-12-04; FastAPI skeleton, PostgreSQL/Alembic schema, actor-scoped repositories, durable queue/worker and local/S3 Parquet storage, authentication/sessions, upload/mapping, power endpoints and quality/frequentist jobs implemented; experiment/plan/decisions, history/compare/replay and result exports implemented; web scaffold (Next.js, i18n, theme, layout, typed API client) implemented; design system, chart components and Overview/data/designer/power pages implemented; quality/frequentist and basic synthetic simulation pages implemented; history/compare, method documentation and browser/session settings implemented; local Compose/container E2E/CI integration implemented; public Vercel/Render/Neon Free demonstration deployed and smoke-tested (T2.20); curated licensed catalog and saved synthetic examples published and verified (T2.21). Code license MIT (owner decision 2026-12-04). Public GitHub repo: https://github.com/felipesembay/ExperimentLab. Owner time budget: at least 4 h/week.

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
- Owner resumed development on 2026-12-04 after the explicit pause; T2.6 completed locally.
- Phase 1 complete. Owner authorized Phase 2 on 2026-12-04.
- T2.1 DONE: API skeleton with health/version, OpenAPI, settings, structured logs and problem responses.
- T2.2 DONE: PostgreSQL schema, Alembic migrations, locked-plan update trigger and append-only audit role/trigger.
- T2.3 DONE: synchronous SQLAlchemy repositories with mandatory actor, SQL ownership predicates, atomic parent checks and generic cross-user 404 errors.
- T2.4 DONE: durable JobQueue/worker with fenced leases, owner concurrency, heartbeat/deadline, bounded retry/recovery and real process tests.
- T2.5 DONE: local/S3-compatible content-addressed Parquet storage, atomic/conditional writes, verified reads and optional SDK.
- T2.6 DONE: Argon2id credentials, PostgreSQL opaque sessions and rate limits, CSRF/Origin/CORS, trusted actors and read-only demo workspace.
- T2.7 DONE: bounded authenticated CSV/Parquet uploads, transactional registration/audit, authorized previews/catalog and immutable validated mappings.
- T2.8 DONE: typed prospective power sizing/inverse/curve/duration endpoints; engine-backed multi-arm/cluster options with guarded demo computation.
- T2.9 DONE: quality/frequentist jobs, owner-scoped enqueue/poll, immutable input/build provenance, validated fenced report/audit publication and confirmation safety.
- T2.10 DONE: experiment lifecycle, hashed plan locks/version reasons/diffs/audit, deterministic evidence-based decisions and independent SQL ship guards (Alembic 0006).
- T2.11 DONE: newest-first scoped history/filtering, side-by-side comparison, exact durable replay and JSON/CSV/Markdown result attachments.
- T2.12 DONE: `apps/web` Next.js 16 scaffold — EN/pt-BR routing, theme, sidebar/breadcrumbs, same-origin API rewrite, OpenAPI-generated types, TanStack Query, i18n lint, Vitest, CI web job. Only route: System status (docs/architecture/web.md).

- T2.13 DONE: light/dark design tokens, self-hosted Geist, localized states/badges/glossary, WCAG AA token checks and axe component verification.
- T2.14 DONE: ECharts CI/forest, prospective power, conversion and quality components, accessible tables and ten SVG snapshots; custom tooltip text escaped.

- T2.15 DONE: Overview/session access, paginated public/own catalog, authenticated upload, versioned metadata/preview and explicit immutable column mapping.
- T2.16 DONE: full plan editor, optimistic lock/reasoned versions/diff, prospective power/MDE/sample size, multi-arm/cluster sizing, curves and duration. Five real browser E2E cases passed.

- T2.17 DONE: quality-first analysis reports and bounded synthetic Simulation Lab, explicit inputs/methods, real worker polling, owner isolation/provenance and EN/pt-BR accessibility. Three new and five existing browser flows passed.

- T2.18 DONE: history/ordered comparison, exact replay and downloads; safe authored-method reader and browser/session settings. Web290 tests and11 real-browser flows passed;47 backend contract tests passed.

- T2.19 DONE: local Compose with restricted credentials, migrations, persistent volumes and trusted gateway; standalone web packaging;12 container E2E in Chrome/Chromium and CI job configured. Full gates passed; remote CI/deployment not run.

- T2.20 DONE (final instance-handover verified 2026-12-07): https://experimentlab-six.vercel.app — Vercel Hobby + Render Free
  combined API/worker + Neon free_v3 DB/private S3. Verified HTTPS proxy, Secure
  sessions/CSRF, demo capabilities and global job/workload caps. Public synthetic
  worker job, source/lock/commit/p-value agreement and restart persistence passed.
  Full649/API484 (91.33%)/fastMC9, web299,11 browser flows and remote CI including
  12 Compose E2E green. Image probe100k synthetic rows,512MiB/0.1CPU: peak484,929,536
  bytes. Actual provider versions/credentials/limits: HANDOFF.md. No paid resources.

- T2.21 DONE: licensed CC0 Marketing full + deterministic100k sample, immutable
  mappings, dedicated non-login curated workspace and2 saved synthetic reports,
  EN/pt-BR Overview and actual exploratory README aggregates. Seed repeated without
  duplicates; live previews/provenance/private isolation passed. Initial second-job
  OOM corrected by per-job public supervisor recycling; two100k-row local jobs
  and2 public jobs completed on first attempts. Backend653/API48890.21%/MC9,
  web302/build, feature CI green. See HANDOFF.md for limits/evidence.
- Requested3 synthetic testing frames exported (5000 binary/4000 continuous/1010
  invalid quality rows), CSV+Parquet+ZIP+pandas loader, seed20261207;2 parser/
  reproducibility tests passed. Guide: docs/datasets/synthetic-testing.md.

## Current UX work

Owner requested clearer UI, pt-BR reports and a dedicated entry screen instead of
showing all tools before login. Chosen style: light with restrained blue. UX.1
comparison prototype DONE locally (http://127.0.0.1:13100), no production changes;
5 Chromium desktop/mobile/axe states passed, exact validated synthetic numbers,
no credential collection or API calls. Lovable found/suggested but not connected.
See docs/architecture/ux-review.md; next UX.2/UX.3 after reviewing the comparison.

## Phase 3 progress

- T3.0 DONE:21-task/150-hour detailed backlog, dependencies, acceptance and M3
  gate; owner authorized 2026-12-07. Final Phase2 CI 47857919627 all green.
- T3.1 DONE locally: Welch/classical one-way ANOVA and Kruskal–Wallis engine
  contracts, explicit hypotheses/assumptions and unavailable-degeneracy handling.
  Spec written before code.80 new unit/reference cases;6 MC checks (4k/20k per
  method) passed. Full gate735 non-MC/core99%, API49090.21%; no dependency/API/UI
  changes or deployment. Evidence/report: HANDOFF.md; statistical multi-arm spec.
- T3.2 TODO next: declared post-hoc families (Tukey–Kramer/Games–Howell/Dunn).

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
Phase 3 authorized 2026-12-07. T3.0 planning DONE; T3.1 omnibus engine DONE locally.
See TASKS.md and docs/planning/phase3.md; Next statistical task: T3.2 post-hoc families; current focus is the UX review.
Retain current free-plan guards, immutable provenance and licensing/synthetic labels.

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

## Previous verification (T2.3, 2026-12-04)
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

## Previous verification (T2.4, 2026-12-04)
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`:
  lint/format clean (123 files), strict mypy clean (55 source files), 3 import
  contracts kept; 295 tests passed (18 MC deselected; core coverage rounded 99 %);
  API/DB suite 137 passed, coverage 84.89 % (gate remains 80 %); fast MC 9 passed
  (19.89 s). Real child processes/CLI are tested, not all traced by parent coverage.
- 29 queue/worker tests, 9 settings/policy tests and one additional populated
  migration test; all prior migration/repository tests retained and passing.
- Alembic upgrade/downgrade/re-upgrade metadata parity and offline SQL rendering
  passed. Head is 0003. Runtime requires migration before worker startup.
- PostgreSQL temporary container stopped/removed. No new dependencies, lockfile,
  statistical engine or numerical tolerance changes. No commit, push or deployment.
- Only `system.ping` is registered by the CLI; statistical handlers remain T2.9.
  Operation, guarantees and at-least-once limitations: docs/architecture/jobs.md.

## Previous verification (T2.5, 2026-12-04)
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`:
  lint/format clean (131 files), strict mypy clean (61 source files), 3 import
  contracts kept; 329 tests passed (18 MC deselected, core coverage rounded 99 %);
  API/DB 171 passed, coverage 87.59 % (gate 80 % unchanged); fast MC 9 passed (21.34 s).
- `uv run --frozen pytest apps/api/tests/test_storage.py -q`: 34 passed, including
  official SDK Stubber contracts without cloud/network calls. Local publication,
  corrupted/missing/oversized/truncated objects, safe paths and SDK absence tested.
- Optional boto3 1.44.18/botocore 1.44.18 extra added to API; dev includes it.
  SDK requires python-dateutil < 3: lock now resolves 2.9.0.post0 instead of 4.0.0.
  Other pre-existing locked package versions and core source unchanged. Full gate
  above passed with this environment; see docs/architecture/storage.md.
- PostgreSQL regression test container stopped/removed. No schema migration,
  bucket, real data upload, commit, push or deployment this turn. Chosen S3 vendor
  interoperability and bucket privacy remain deployment checks.


## Previous verification (T2.6, 2026-12-04)
- Dependencies T2.3/accepted ADR-0008 DONE; resumed on owner's request.
- `TEST_DATABASE_URL=<disposable PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  passed with all production changes: lint/format, strict mypy, 3 import contracts,
  362 tests, API/DB204 (89.61 % coverage), fast MC 9 (21.19 s).
- After two final environment-driven factory/lifecycle tests, same environment
  `make lint typecheck imports cov test-api` → clean; 364 tests passed, core 99 %;
  API/DB206 passed, 89.98 % coverage. Auth suite35 passed, using synthetic accounts
  and runtime grants. No changed core code/thresholds/tolerances or skipped tests.
- Alembic0004 adds session/rate tables. API uses Argon2id, digest-only opaque
  sessions, rotation/logout/all/expiry, CSRF/Origin/CORS, persistent rate limits,
  trusted actors and read-only demo policy. See docs/architecture/authentication.md.
- API adds argon2-cffi/email-validator; four new lock packages, no existing version
  changes. Core imports of auth libraries are forbidden. Disposable PG stopped.
- Same-site browser/API transport needed for cookies; deployment/proxy/TLS checks
  remain T2.20. Email verification/reset/OAuth deferred; NFR-06 deletion/retention
  and object lifecycle remain M2 work, not claimed complete by authentication.
- No seed data, real credentials, commit, push, cloud provisioning or deployment.


## Previous verification (T2.7, 2026-12-04)
- Dependencies T2.5/T2.6 DONE; authenticated uploads, catalog/detail, display-only
  previews and immutable mapping endpoints implemented. Typed OpenAPI contracts.
- `TEST_DATABASE_URL=<disposable local PostgreSQL16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → lint/format clean (145 files), mypy strict clean (70 files), 3 import contracts
  kept; 440 tests passed (18 MC deselected, core 99 %); API/DB 282 passed, 91.75 %
  coverage; fast MC 9 passed (20.12 s). T2.7 adds 76 synthetic unit/property/HTTP cases.
- Input limits: bytes/rows/columns/cells/decoded size/string size and per-instance
  upload capacity, independent of Content-Length. Checksum zstd storage; atomic
  metadata/audit; cross-user denied before object access. No row cleaning or
  statistical inference. Preview escaping/truncation/JSON representations never
  mutate stored analysis values. See docs/architecture/uploads.md/HANDOFF.md.
- API adds python-multipart 0.0.34, tested minimum; no existing locked versions or
  core source/tolerances changed. No new migration. Disposable PG stopped/removed.
- Native-parser OS memory/deadlines/disk quotas remain deployment checks; shared
  object GC/deletion/retention remain NFR-06 lifecycle work. Public mappings are
  read-only and curated seeding remains T2.21. Profiling/analysis remain T2.9.
- No real data, cloud calls, commit, push or deployment.


## Previous verification (T2.8, 2026-12-04)
- T2.1 prerequisite DONE. Prospective power POSTs implement n/power/MDE for binary
  and continuous designs, multi-arm correction/allocation, cluster sizing, duration
  and bounded curves. Engine results/assumptions/warnings retained in typed wrappers.
- Visitor computations use pre-auth CSRF/Origin plus existing rates; the exact
  POST-only allowlist grants no business writes. 16-KiB JSON/50-point and numerical
  support limits are explicit. No observed outcomes/p-values or retrospective mode.
- `TEST_DATABASE_URL=<disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → lint/format clean (152 files), strict mypy clean (75 files), 3 import contracts;
  514 tests passed (18 MC deselected, core 99 %); API/DB 356 passed, 92.66 % coverage;
  fast MC 9 passed (21.91 s). Final envelope/assumption-text consolidation:
  same environment `make lint typecheck imports test-api` → clean, 356 passed, 92.66 %.
- 74 new real-session HTTP cases compare exact engine contracts or floating results
  at rtol 1e-10/atol 1e-12; boundary, security, warning and OpenAPI checks included.
  No tests skipped, scientific tolerances/core source/dependencies/migration changed.
- See docs/architecture/power-api.md and HANDOFF.md for support ranges, fractional
  modeled treatment counts and operational limits. No latency benchmark claimed.
- Disposable PG stopped/removed. No commit/push/deploy/cloud resources or real data.


## Latest verification (T2.9, 2026-12-04)
- Dependencies T2.4/T2.7 DONE. Quality/frequentist enqueue/poll and analysis.run CLI
  handler execute explicit existing engine methods with snapshots, source/build/
  lock/seed provenance, declared correction families and typed structured results.
- Alembic 0005 validates true confirmation and rejects unsafe ship references;
  supervisor publishes run/job/quality/audit in one fenced transaction. Critical,
  unmatched, observational or otherwise unsupported analyses remain non-confirmatory.
- `TEST_DATABASE_URL=<disposable PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  →lint/format clean (166 files), strict mypy clean (85 files), 3 import contracts;
  559 tests passed (18 MC deselected, core 99 %), API/DB 394 passed, 90.58 % coverage,
  fast MC 9 passed (20.00 s). 45 new computation/integration/reporting cases.
- Numerical stats/power/quality methods and tolerances unchanged. Engine reporting
  now validates optional multiplicity context: raw-tail explanation stays raw,
  adjusted p drives family rejection, pointwise intervals imply no simultaneous
  practical claim. EN/pt-BR regressions included. No dependencies/lock changes.
- API/worker require shared immutable build, explicit EXPERIMENTLAB_GIT_SHA and
  deployed EXPERIMENTLAB_LOCK_PATH. Counts/shapes/work budgets are documented;
  no host memory/latency guarantee claimed. Existing NFR-06 lifecycle work remains.
- See docs/architecture/analysis-runs.md/HANDOFF.md for contracts/evidence. No early
  plan/decision endpoints; T2.10 remains next. Disposable PG stopped/removed.
- No real data, paid/cloud resources, commit, push or deployment.

## Latest verification — T2.10 (2026-12-04)
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable PG16 admin URL> make check` passed:588 non-MC, API425 (90.56%), fastMC9;
  ruff, strict mypy90files and import contracts clean. Two later collected
  integration probes included in API425; final ruff/format177files passed.
- Decision scope is two-arm additive z/Welch/Student; other practical estimands
  remain inconclusive. Documented policy and limitations in decision-rules.md.
- No exact token counter available. Owner authorized continued tasks if context
  permits. T2.11 next; temporary PG retained for local continuation, no push/deploy.

## Latest verification — T2.12 (2026-12-04)
- `make web-check` (= `pnpm check` in apps/web): ESLint 0 warnings (incl. i18n rules),
  Prettier, `next typegen` + `tsc`, Vitest 32 passed, `next build` (static /en, /pt-BR).
- Python side (only `scripts/export_openapi.py` added): ruff/format clean (186 files),
  strict mypy 92 files + script, 3 import contracts kept, `make openapi-check` up to
  date, `pytest apps/api/tests` 154 passed. DB/MC suites not rerun (no API/engine change).
- Real smoke: uvicorn API (loopback :18000) + `next start`; locale redirects,
  rewritten health/version, localized pages/404 and API-down message checked in
  headless Chrome (desktop/mobile, light/dark). Servers stopped afterwards.

## Previous verification — T2.11 (2026-12-04)
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable PG16 admin URL> make check` passed: 602 non-MC (core99%), API437 (91.07%), fastMC9;
  ruff/format182files, strict mypy92files and 3 import contracts clean.
- Targeted12 cases passed, including real proportion/bootstrap/permutation replay,
  ownership/CSRF, export text protection and size limits. Numerical equality drops
  only new run IDs and computed timestamps; no rounding/tolerance relaxation.
- No exact token counter exposed; used available context for T2.11 continuation.
  Next T2.12. No commit/push/deploy or dependency change this turn.
- Temporary local PostgreSQL test container stopped after successful checks.

## Latest verification — T2.13/T2.14 review (2026-12-04)
- Web lint/format/types clean; Vitest 198 passed across11files. Dedicated
  `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:18000 pnpm --dir apps/web build` passed.
- Initial combined build hit local Turbopack socket EPERM; authorized standalone
  build succeeded after its cache reset. No tests skipped or settings weakened.
- Real Chrome smoke: pt-BR/EN language switch, light/dark, mobile navigation,
  no horizontal overflow/JS errors; actual page axe A/AA clean in both themes.
- Full `make check` with disposable PG16:602 non-MC, API437 (91.07%), fastMC9;
  lint/types/import contracts/OpenAPI drift clean. Logs: HANDOFF.md.
- User authorized commit/push of pending tasks. Identity verified Felipe Sembay /
  GitHub felipesembay, no AI coauthor. Preview kept on127.0.0.1:13000, API18000;
  existing projects on3000/8000 untouched. No deployment.

## Latest verification — T2.15/T2.16 (2026-12-04)
- `pnpm --dir apps/web check`: lint/format/typegen/tsc,224 Vitest tests/14files and
  production build passed (log /tmp/t215-web-final.log).
- `uv run python scripts/check_pages_e2e.py`:5 passed in 7.6 s, production Next + real
  API/runtime DB role + disposable PG16 + Chrome. Includes actual server conflicts,
  CSRF rejection, logout privacy, SVG display, mobile pt-BR and real-page axe.
- `make lint typecheck imports openapi-check`:190 Python files formatted, strict
  mypy92files,3 import contracts and OpenAPI drift clean. API unit154 passed (3.31s).
  No engine formulas, validation tolerances, schema or backend production code changed.
- Development-only @playwright/test1.65.2 added for the specified E2E acceptance.
  Runtime dependency versions unchanged. No remote publication/deployment this task.
- `make web-preview` starts an empty disposable workspace and prints its loopback
  URL; Ctrl+C deletes its data. Real account/data persistence requires normal API
  configuration. See HANDOFF.md and docs/architecture/product-pages.md.


## Latest verification — T2.17 (2026-12-04)

- `make check` with disposable local PostgreSQL:634 non-MC; API469 passed with
  91.13% coverage; fast MC9; ruff/types/import contracts/OpenAPI clean.
- Final simulation publication checks (negative RMSE/inverted bands included):
  `uv run pytest apps/api/tests/test_simulations.py apps/api/tests_db/test_simulation_jobs.py -q`
  →32 passed. No statistical tolerance or engine changes.
- Full `pnpm --dir apps/web check` with explicit local API origin:236 Vitest
  tests/15files; lint/format/type generation/TypeScript and production build passed.
- `uv run python scripts/check_pages_e2e.py` →3 new E2E passed (21.0s) and5
  previous E2E passed (7.3s), realPG/API/worker/Chrome, SVG/axe/pt-BR/mobile.
- T2.15/T2.16 existing changes preserved; no new commit, push or deployment.
  Next authorized work would be T2.18. Full evidence and limits: HANDOFF.md.


## Latest verification — T2.18 (2026-12-04)

- Full `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →lint/format/type generation/TypeScript clean,290 Vitest tests/20files and
  production build passed. Markdown sources included in server traces.
- `uv run python scripts/check_pages_e2e.py` →11 passed (3 analysis +5 product +3
  tracking/settings/docs), actual PostgreSQL/API/worker/Chrome; SVG/axe/pt-BR/mobile,
  replay/downloads/equality/differences/logout isolation, preferences/session revoke
  and unknown-document HTTP404 verified.
- Disposable PG16 `uv run pytest apps/api/tests_db/test_run_history.py apps/api/tests_db/test_auth.py apps/api/tests/test_result_exports.py -q`
  →47 passed (22.33s). Ruff/format/mypy97/import contracts/OpenAPI drift clean.
- New presentation dependencies: react-markdown10.1.0/remark-gfm4.0.1; no core/API
  schema/formula/tolerance changes. Existing local T2.15–T2.17 work preserved.
  No commit/push/deployment. Next: T2.19; exact evidence/boundaries in HANDOFF.md.


## Latest verification — T2.19 (2026-12-04)

- Disposable PG16 `UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check` →640
  non-MC passed, API475 passed (91.19% coverage), fastMC9; lint/format/mypy97/
  3 import contracts/OpenAPI drift clean.6 new container setup safeguard cases.
- `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →290 Vitest tests/20files, lint/format/types and standalone production build passed.
- `PAGES_E2E_CHANNEL=chromium python3 scripts/check_compose_e2e.py` →12 passed
  against actual containers (3 analysis +5 product +3 tracking/settings/docs +1
  restart recovery). Chrome also passed all12. Roles/IP-spoof checks and repeated
  migration passed; owned temporary services/volumes removed. Normal Compose startup
  without test override and packaged method reader also passed.
- Workflow validated with official checksum-verified actionlint1.7.12; CI job
  configured, no remote GitHub run claimed. No push or deployment performed.
- Instructions: docs/architecture/compose.md. Local generated secrets ignored by
  Git/build context; `.env` untouched. Existing T2.15–T2.18 local work preserved.

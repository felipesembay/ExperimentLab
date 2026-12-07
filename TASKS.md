# Tasks

Status values: `TODO` · `IN_PROGRESS` · `BLOCKED` · `REVIEW` · `DONE`. Priority: P0 (critical path) · P1 (required for milestone) · P2 (nice to have).
Phases 1–3 are detailed; Phases 4–9 remain epic-level until their phase starts. Effort in hours.

Each task: **ID · Title** — Priority · Effort · Depends · Status · Epic / User story · Acceptance · Files · Tests.

---

## Phase 0 — Discovery & architecture

| ID | Title | Status |
|---|---|---|
| T0.1 | Environment analysis | DONE |
| T0.2 | Critical scope analysis & risks (docs/planning/phase0-analysis.md) | DONE |
| T0.3 | MVP definition (PROJECT_SPEC §1.2) | DONE |
| T0.4 | Architecture, data model, API contracts (docs/architecture/overview.md) | DONE |
| T0.5 | ADRs 0001–0010 | DONE (owner approved 2026-12-03) |
| T0.6 | Data catalog + manifests (sources identified, not downloaded) | DONE |
| T0.7 | Statistical specs for MVP + validation protocol | DONE |
| T0.8 | Roadmap, backlog, continuity docs | DONE |

---

## Phase 1 — Statistical engine (≈112 h) — 16/16 tasks DONE (2026-12-04)

### T1.1 · Repository & tooling bootstrap
P0 · 6 h · Depends: M0 · DONE · E1 — *As a developer, I want a reproducible Python workspace so any agent can run tests identically.*
- Acceptance: `uv sync` creates Python 3.12 env; `packages/core` installable as `experimentlab`; ruff, mypy --strict, pytest, hypothesis, import-linter configured; `pre-commit` hooks; GitHub Actions workflow (lint, types, unit, fast MC) — workflow file only, no push without approval.
- Files: `pyproject.toml`, `.python-version`, `uv.lock`, `packages/core/pyproject.toml`, `packages/core/src/experimentlab/__init__.py`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.importlinter`.
- Tests: smoke import test; import-linter contracts pass.
- Subtasks: workspace root · core package · lint/type config · CI workflow · Makefile/justfile with `test`, `test-mc`, `lint`.

### T1.2 · Result contracts
P0 · 6 h · Depends: T1.1 · DONE · E1
- Acceptance: Pydantic v2 frozen models `AnalysisResult`, `PowerResult`, `QualityReport`, `CheckResult`, `SimulationResult`, `MetricSpec`, `ExperimentPlan` matching PROJECT_SPEC §6; `schema_version`; JSON Schema export script.
- Files: `experimentlab/contracts/*.py`, `scripts/export_schemas.py`.
- Tests: round-trip serialization; schema snapshot test.

### T1.3 · Power analysis
P0 · 10 h · Depends: T1.2 · DONE · E2 — *As a PM, I want sample size and duration for my MDE.*
- Acceptance: all formulas in docs/statistics/power-analysis.md §1–5; solve for n/MDE/power; curves; warnings (rare events, few clusters).
- Files: `experimentlab/power/{proportions,means,multi_arm,cluster,duration,curves}.py`.
- Tests: vs statsmodels (rtol 1e-2), closed-form cases, property tests (monotonicity: n ↓ as MDE ↑; power ↑ with n), MC check of achieved power (fast + full).

### T1.4 · Binary-metric tests
P0 · 12 h · Depends: T1.2 · DONE · E3
- Acceptance: z-test, χ², Fisher, logistic regression, RD/RR/OR with CIs (Wald, Newcombe), Cohen's h, lifts; each returns `AnalysisResult` with assumptions/diagnostics.
- Files: `experimentlab/stats/{proportions,contingency,logistic,effect_sizes}.py`.
- Tests: reference vs SciPy/statsmodels (rtol 1e-10); MC type I & coverage (z-test, Newcombe); rare-event documented under-coverage test for Wald.

### T1.5 · Continuous-metric tests
P0 · 10 h · Depends: T1.2 · DONE · E3
- Acceptance: Welch, Student, Mann–Whitney (+ rank-biserial, Hodges–Lehmann), Cohen's d / Hedges' g, lifts with delta-method relative CI.
- Files: `experimentlab/stats/{means,nonparametric}.py`.
- Tests: reference vs SciPy; MC type I under heteroscedasticity (Welch passes, Student documented failure for unequal n & variances); skewed scenario.

### T1.6 · Resampling: bootstrap & permutation
P1 · 8 h · Depends: T1.5 · DONE · E3
- Acceptance: percentile & BCa CI (stratified by arm), permutation test; seeded; vectorized; memory-bounded batches.
- Tests: vs `scipy.stats.bootstrap` / `permutation_test` same seed; MC coverage skewed scenario (band per protocol).

### T1.7 · Multiple comparisons
P1 · 3 h · Depends: T1.2 · DONE · E3
- Acceptance: Bonferroni, Holm, BH with adjusted p and decisions; family declaration.
- Tests: vs `statsmodels multipletests` (exact); MC FWER/FDR control.

### T1.8 · Simulation core
P0 · 10 h · Depends: T1.2 · DONE · E5
- Acceptance: generators (binary, normal, lognormal, count; allocation; effect; outliers; MCAR missing; clusters with ICC), Monte Carlo runner with SeedSequence, parallel via processes, results as `SimulationResult`; peeking simulation.
- Files: `experimentlab/simulation/{generators,montecarlo,scenarios}.py`.
- Tests: generator moments within tolerance; reproducibility (same seed → identical).

### T1.9 · Data quality & SRM
P0 · 10 h · Depends: T1.2 · DONE · E4
- Acceptance: checks DQ-01…DQ-12 per docs/statistics/data-quality.md; severity → overall status rule; `insufficient_information` handling.
- Files: `experimentlab/quality/{checks,srm,balance,report}.py`.
- Tests: synthetic fixtures triggering each check; SRM vs `scipy.stats.chisquare`; SMD formula tests; property test: overall status monotone in severity.

### T1.10 · Interpretation templates
P1 · 6 h · Depends: T1.4, T1.5, T1.9 · DONE · E3
- Acceptance: EN + pt-BR templates; practical-significance classification; follows interpretation-rules.md.
- Tests: forbidden-phrase negative tests; snapshot tests per classification.

### T1.11 · Validation suite & report
P0 · 8 h · Depends: T1.3–T1.8 · DONE · E1
- Acceptance: scenario grid (validation-protocol §3); pytest markers `mc`, `fast`; full run report (markdown) with seed, versions, hardware in `docs/reports/validation/`.
- Tests: the suite itself; CI runs fast subset ≤ 60 s.

### T1.12 · Dataset manifests loader & checksums
P1 · 5 h · Depends: T1.2 · DONE · E6
- Acceptance: loader reads `configs/datasets/*.yaml`; download via Kaggle API (token from env, never committed); sha256 recorded; bronze (raw) → silver Parquet; license field verified manually and recorded.
- Files: `experimentlab/datasets/`, `pipelines/ingestion/ingest_public.py`.
- Tests: manifest schema validation; checksum mismatch raises; no network in unit tests (fixtures).

### T1.13 · Ingest Marketing A/B + Cookie Cats
P1 · 3 h · Depends: T1.12 · DONE · E6 · (anonymous kagglehub download worked; no token needed)
- Acceptance: both datasets in silver Parquet; manifests updated with sha256, rows, date, license; catalog updated.

### T1.14 · Analysis notebooks (Marketing A/B, Cookie Cats)
P1 · 8 h · Depends: T1.4–T1.10, T1.13 · DONE · E3
- Acceptance: notebooks use only engine APIs; quality report first; results with CIs, effect sizes, multiplicity where relevant; limitations section; executed outputs committed (small) via jupytext pairing.
- Files: `notebooks/01_marketing_ab.py/.ipynb`, `notebooks/02_cookie_cats.py/.ipynb`.

### T1.15 · Method docs completion
P1 · 4 h · Depends: T1.3–T1.10 · DONE
- Acceptance: each implemented method has spec section updated with implementation notes and test links.

### T1.20 · Reference verification
P1 · 3 h · Depends: — · DONE 2026-12-04 (R01–R22 verified via Crossref/arXiv/OpenAlex/Open Library/HTTP; R24–R31 added for implemented methods)
- Acceptance: R01–R22 checked (DOI/ISBN/URL); status updated in docs/references.md.

---

## Phase 2 — MVP web (≈179 h)

| ID | Title | Pri | h | Depends | Acceptance (summary) | Tests | Status |
|---|---|---|---|---|---|---|---|
| T2.1 | API skeleton: FastAPI app, settings, structlog, problem+json errors, health/version | P0 | 6 | M1 | `uvicorn` runs; OpenAPI served | API smoke | DONE |
| T2.2 | DB schema + Alembic migrations (ER in architecture §5), immutability trigger, audit role | P0 | 10 | T2.1 | upgrade/downgrade clean | migration tests | DONE |
| T2.3 | Repositories (SQLAlchemy 2, synchronous) with actor scoping | P0 | 8 | T2.2 | every query owner-scoped | cross-user 404 tests | DONE |
| T2.4 | Job queue + worker (ADR-0005), timeouts, retries | P0 | 8 | T2.2, T2.3 | jobs survive restart | concurrency tests | DONE |
| T2.5 | Object storage adapter (local FS / S3-compatible) | P1 | 4 | T2.1 | content-addressed Parquet | unit | DONE |
| T2.6 | Auth (ADR-0008), sessions, CSRF, rate limiting, demo workspace | P0 | 14 | T2.3, ADR-0008 | security checklist | security tests | DONE |
| T2.7 | Upload + validation + Parquet conversion + mapping endpoints | P0 | 10 | T2.5, T2.6 | limits enforced; formula injection safe | fuzz/edge cases | DONE |
| T2.8 | Power endpoints | P1 | 4 | T2.1 | matches engine | API tests | DONE |
| T2.9 | Analysis runs: quality + frequentist via jobs; confirmatory flag; provenance | P0 | 10 | T2.4, T2.7 | FR-TRK-01, FR-DQ-03 | integration | DONE |
| T2.10 | Experiments, plan versions, lock, diff, audit, decisions (BR-01/02) | P0 | 10 | T2.3 | FR-DES-01…04 | integration | DONE |
| T2.11 | History, compare, rerun, export JSON/CSV/MD | P1 | 8 | T2.9 | FR-TRK-02, FR-EXP-01 | reproducibility test | DONE |
| T2.12 | Web scaffold: Next.js App Router, TS, Tailwind, shadcn/ui, next-intl, theme, layout (sidebar, breadcrumbs), OpenAPI TS types, TanStack Query | P0 | 10 | T2.1 | builds; i18n lint | Vitest | DONE |
| T2.13 | Design system & visual identity (tokens, typography, states: loading/empty/error, educational tooltips) | P1 | 8 | T2.12 | WCAG AA contrast | axe | DONE |
| T2.14 | Chart library (ECharts): CI plot, forest, power curve, conversion by variant, quality dashboard | P1 | 10 | T2.12 | units/legends/no truncated axes misuse | visual snapshot | DONE |
| T2.15 | Pages: Overview, Data Catalog, Dataset Explorer, mapping UI | P1 | 10 | T2.7, T2.14 | | E2E | DONE |
| T2.16 | Pages: Experiment Designer (pre-registration), Power Analysis | P0 | 12 | T2.8, T2.10 | | E2E | DONE |
| T2.17 | Pages: Data Quality, Frequentist Analysis, Simulation Lab (basic) | P0 | 12 | T2.9, T2.14 | | E2E | DONE |
| T2.18 | Pages: History/compare, Documentation (method docs rendered), Settings | P1 | 6 | T2.11 | | E2E | DONE |
| T2.19 | Docker Compose (db, api, worker, web), Playwright E2E smoke, CI extension | P0 | 8 | T2.15–T2.18 | `docker compose up` works | E2E in CI | DONE |
| T2.20 | Demo deployment (Vercel + host per ADR-0007), demo mode, budget guards | P0 | 8 | T2.19, ADR-0007, **owner authorization** | public URL, US$ 0 | smoke on deployed | DONE |
| T2.21 | Seed public datasets into demo, README results section | P1 | 3 | T2.20 | licensed catalog, saved examples, README | idempotent seed + live/browser/full gates | DONE |

Phase 2 start authorized by the owner on 2026-12-04, following the completed M1.

T2.1 completion (2026-12-04): installable `apps/api` workspace member, validated
settings, JSON request logs, request IDs, RFC 9457 errors, health/version,
OpenAPI/Swagger, Makefile commands and API coverage gate in CI. Acceptance verified
with 9 API tests (97.96 % API coverage) and a real uvicorn HTTP smoke. Full local
gate evidence: HANDOFF.md.

T2.2 completion (2026-12-04): twelve-table PostgreSQL schema, frozen Alembic
revisions 0001/0002, role bootstrap, locked-plan update trigger, append-only audit
permissions/trigger, relational constraints and CI PostgreSQL service. Verified
25 real database tests plus CLI upgrade/current/check/downgrade/re-upgrade.
Full gate: 197 tests passed; API suite 39 passed (98.60 %); fast MC 9 passed.
Operation details: docs/architecture/database.md. Published to GitHub as `6a19278`
on owner authorization (2026-12-04); authorship corrected to `felipesembay`, no AI
coauthor trailer.

T2.3 completion (2026-12-04): actor-required synchronous repositories for all twelve
resources. Reads/writes carry ownership predicates; parent references are checked
atomically on insert; public dataset metadata is read-only; missing and foreign
IDs map to the same RFC 9457 404. Field allowlists prevent ownership/relation
reassignment; no repository commits. Evidence: 59 new isolation tests under the
runtime role; full gate 256 passed + 9 fast MC; final API/DB gate 98 passed,
97.06 % coverage. See HANDOFF.md and docs/architecture/repositories.md.
Authentication wiring completed in T2.6 below.

T2.4 completion (2026-12-04): JobQueue protocol, PostgreSQL adapter, standalone
worker, migration 0003 leases/fencing, per-owner limits, heartbeat/deadline,
exponential retry/recovery and atomic run/job completion. Claimed jobs survive
abrupt process exit; stale tokens cannot overwrite later attempts. Real timeout,
SIGTERM and Linux parent-death cleanup verified. Gate: 295 tests passed, API/DB
137 passed (84.89 % coverage, threshold unchanged at 80 %), fast MC 9 passed.
New coverage: 29 queue/worker integration tests, 9 policy/settings tests and one
populated lease-migration regression. See HANDOFF.md and docs/architecture/jobs.md.
Statistical handlers/endpoints remain T2.9.

T2.5 completion (2026-12-04): content-addressed Parquet protocol, local atomic
no-overwrite publication, S3 conditional writes and verified read snapshots.
Synthetic classification is explicit in keys/metadata; bounded streaming and
corruption/error cleanup verified. SDK is an optional API extra. Evidence:
34 new unit/SDK contract tests; full gate 329 passed, API/DB 171 passed (87.59 %),
fast MC 9 passed. No cloud resources used; provider interoperability is a deployment
check. Dependency resolution change documented in HANDOFF.md/storage.md.
Next task at T2.5 completion was T2.6; now completed below.

T2.6 completion (2026-12-04): backend-owned Argon2id credentials, opaque PostgreSQL
sessions and shared rate limits (migration 0004), login rotation, expiry/revocation,
CSRF/Origin/CORS checks, trusted HTTP actors and read-only demo owner policy.
35 new security/migration/runtime-configuration tests use synthetic accounts and
real PostgreSQL runtime grants. Final gate: 364 tests; API/DB206, 89.98 % coverage;
fast MC 9 passed with unchanged production code. Full evidence: HANDOFF.md. HTTP contracts,
settings and security checklist: docs/architecture/authentication.md. No frontend,
upload/analysis routes, seed data or deployment. Same-site routing required for
cookie transport; deferred email/reset and NFR-06 lifecycle work remain explicit
M2 boundaries. Next task at T2.6 completion was T2.7, now completed below.

T2.7 completion (2026-12-04): bounded authenticated multipart CSV/Parquet uploads,
strict input/type/encoding/structural/decoded limits, clean zstd conversion and
SHA-256 metadata registration with atomic audit. Authorized catalog/detail and
display-only previews, immutable role-validated mappings, per-instance upload
capacity and typed multipart/response OpenAPI. 76 new synthetic edge/property/HTTP
tests; full gate 440 passed, API/DB 282 (91.75 % coverage), fast MC 9 passed. No rows
cleaned away or statistical conclusions added. Exact evidence: HANDOFF.md;
contracts/limits/display/storage lifecycle boundaries: docs/architecture/uploads.md.
Public mapping writes remain denied; T2.21 seeds curated mappings. T2.8 follows below.

T2.8 completion (2026-12-04): five typed prospective power POSTs (proportions/means
n/power/MDE, multi-arm, curves, duration) backed by existing engine calls, optional
cluster sizing, per-point assumptions/warnings and explicit effect direction.
Anonymous demo calculations retain pre-auth Origin/CSRF/rate checks; no business
persistence or workspace write. Strict request/design bounds and typed OpenAPI.
74 new synthetic-design HTTP cases; full gate 514 passed, API/DB 356 (92.66 %),
fast MC 9 passed; final API envelope/text consolidation 356 passed, 92.66 %.
No core numerical, dependency, migration or tolerance changes. Full evidence:
HANDOFF.md; contracts/limits/approximations: docs/architecture/power-api.md. T2.9 follows below.

T2.9 completion (2026-12-04): owner-scoped run enqueue/poll, explicit quality-first
frequentist jobs/CLI registry, immutable input/build/lock/seed provenance, typed
AnalysisResult/QualityReport and declared correction families. Live fenced atomic
job/run/report/audit publication; Alembic 0005 confirmation and unsafe-ship safety.
Deterministic reporting keeps raw-tail interpretation separate from adjusted family
decisions; numerical formulas/tolerances unchanged. 45 new tests; full gate 559,
API/DB 394 (90.58 %), fast MC 9 passed. Evidence: HANDOFF.md; contracts/configuration/
bounds: docs/architecture/analysis-runs.md. Complete experiment/plan/decision policy
remains T2.10 (next); no early CRUD/UI/deployment or new dependencies.

T2.10 completion (2026-12-04): scoped experiment lifecycle, concurrent plan versions,
hashed immutable locks, reasoned draft edits/diff/audit, versioned deterministic
recommendations/decisions and Alembic0006 ship guards. Referenced plans cannot be
retroactively locked/edited; archived experiments reject new work. Full gate588
non-MC passed, API425 passed (90.56%), fastMC9 passed. Evidence: HANDOFF.md;
contracts/limits: docs/architecture/experiments.md, docs/statistics/decision-rules.md.

T2.11 completion (2026-12-04): scoped newest-first history/filtering, bounded
side-by-side comparisons, exact frozen-input replay with audited source link and
JSON/CSV/Markdown result attachments. Real-worker deterministic/bootstrap/permutation
replay is exact after removing execution IDs/timestamps. Spreadsheet/Markdown
text protections and 1 MiB export cap tested. Full gate: 602 non-MC, API 437
(91.07% coverage), fast MC 9 passed. See HANDOFF.md and
docs/architecture/run-history.md. T2.12 web scaffold is next.

T2.12 completion (2026-12-04): `apps/web` Next.js 16 App Router scaffold
(TypeScript strict, Tailwind 4, shadcn/ui Radix, next-intl EN/pt-BR with locale
root param and proxy negotiation, next-themes light/dark/system, sidebar +
breadcrumbs + skip link, TanStack Query, same-origin `/api/v1` rewrite, typed
client from generated OpenAPI types with RFC 9457 error classification). Only
route: System status (real health/version). NFR-08 i18n lint (JSX text and
literal accessible names) verified against a probe. `pnpm check`: lint, Prettier,
typecheck, 32 Vitest tests, production build; real `next start` + uvicorn smoke in
headless Chrome. CI web job and OpenAPI drift checks added. See
docs/architecture/web.md and HANDOFF.md. Next: T2.13 design system.

T2.13/T2.14 completion verified (2026-12-04): design tokens, self-hosted Geist,
localized feedback/status/glossary components, WCAG AA token checks and component
axe tests; ECharts CI/forest, power, variant-rate and quality charts with data-table
alternatives and ten SVG snapshots. Reviewed Claude's implementation and fixed
HTML escaping of custom tooltip labels/units with two regression tests.
Web lint/format/typecheck and 198 Vitest tests (11 files) passed; production
`pnpm --dir apps/web build` passed. Browser EN/pt-BR, light/dark and mobile smoke
passed, with no JS errors or horizontal overflow; real-page axe light/dark clean.
Backend `make check`: 602 non-MC, API437 (91.07%), fastMC9, OpenAPI drift clean.
See HANDOFF.md, docs/architecture/design-system.md and charts.md.
Next: T2.15 product pages; charts are components, not a separate product route.

T2.15/T2.16 completion (2026-12-04): localized Overview/session access,
paginated catalog/upload, versioned explorer and immutable role mappings; complete
plan designer with explicit allocation/metrics/method, saved-hash lock, reasoned
versions and server diff; prospective proportions/means sizing/power/MDE,
multi-arm/cluster sizing, sensitivity curves and duration. No browser solver.
New writes use current CSRF/cookies without automatic retries; workspace caches
are cleared on account changes. Full web gate224 tests/14 files + build passed;
5 real PostgreSQL/Chrome E2E passed (7.6 s), including stale edits, forbidden writes,
logout isolation, actual SVGs and axe contrast. Python lint/types/import/OpenAPI
clean; API unit154 passed. Evidence/commands: HANDOFF.md; docs/architecture/product-pages.md.
Next T2.17 analysis pages. Preview is disposable, not deployed infrastructure.


T2.17 completion (2026-12-04): localized quality/frequentist pages with explicit
owned inputs/methods, durable enqueue/poll, quality-first reports, separate raw and
adjusted p-values, compatible additive interval/rate plots, exploratory and
synthetic flags, assumptions and provenance. Basic synthetic Simulation Lab reuses
validated binary/continuous/peeking engine methods through bounded, owner-scoped
jobs with fenced atomic publication; no new dependencies, schema or core formulas.
Full backend gate634 non-MC, API469 (91.13%), fastMC9; final publication hardening32
focused cases passed. Frontend236 tests/15files and production build; real
PostgreSQL/API/worker/Chrome E2E3 new +5 existing passed, including axe/mobile/PT.
Exact commands/results: HANDOFF.md; contracts: docs/architecture/analysis-pages.md
and docs/statistics/simulation-lab.md. Next: T2.18 history/compare/docs/settings.


T2.18 completion (2026-12-04): history filters/pagination, ordered2…10-run
comparison with server input/equality metadata, quality-first details, exact replay
and bounded authenticated JSON/CSV/Markdown downloads. Public method reader renders
9 allowlisted repository Markdown documents without HTML/MDX; source hashes,
locale-aware links, server file tracing and pre-stream HTTP404 guard. Settings
provide browser theme/language, actual identity/expiry and confirmed all-session
revocation. Full web gate290 tests/20files + build;11 realPG/API/worker/Chrome E2E;
47 backend history/export/auth checks. No statistical/backend schema changes.
Evidence: HANDOFF.md; docs/architecture/tracking-pages.md. Next: T2.19 Compose/E2E/CI.


T2.19 completion (2026-12-04): locked non-root API/worker and standalone web images,
PostgreSQL16, idempotent one-shot role/migration setup, persistent DB/objects,
private file secrets and a same-origin gateway with exact trusted peer discovery.
Isolated Compose E2E runner validates role restrictions, forged-header rejection,
12 real-browser flows and queued-job/object/session recovery after DB/API restart.
Normal Compose startup without test override passed. CI adds Buildx/Chromium,
container E2E and redacted failure artifacts; actionlint1.7.12 clean. Full backend
640 non-MC/API475 (91.19%)/fastMC9; web290/20files + standalone build; all12 E2E
passed with Chrome and managed Chromium. Evidence: HANDOFF.md; local commands and
boundaries: docs/architecture/compose.md. No remote CI execution/push/deployment.
Next task after T2.19 was T2.20 (completed below).

T2.20 completion (2026-12-07; initial deployment 2026-12-04): owner-authorized public demonstration deployed at
https://experimentlab-six.vercel.app with Vercel Hobby, one Render Free API/worker
and Neon free_v3 PostgreSQL/private object storage. HTTPS authenticated proxy,
Secure sessions/CSRF, closed public registration/uploads, atomic global job quotas
and explicit workload caps. Actual-image100k synthetic-row resource probe passed
within512MiB/0.1CPU; real deployed synthetic job and restart/session/result/S3
persistence smoke passed, with matching source/lock/commit and engine p-value.
Backend649/API484 (91.33%)/fastMC9; frontend299 + build;11 native browser E2E;
remote CI47467007287 engine/web/12-case Compose E2E all green. No paid resources.
Detailed evidence/versions/limits: HANDOFF.md; docs/architecture/deployment.md.
T2.21 completed2026-12-07: approved CC0 full/sample catalog and immutable mappings,
disabled-login curated workspace,2 saved synthetic reports, EN/pt-BR Overview and
exploratory README aggregates. Seed repeated without duplicates; public previews,
provenance, private-route isolation and actual worker execution verified. Initial
second-job OOM documented and fixed with per-job public supervisor recycling;
two100k-row512MiB/0.1CPU image jobs and two public jobs passed attempts[1,1].
Backend653/API488 (90.21%)/fastMC9; web302/build; CI and evidence in HANDOFF.md.
Owner's3 additional synthetic CSV/Parquet frames generated, upload-parser tests2
passed; see docs/datasets/synthetic-testing.md. Phase2 complete.

---

## UX comparison — owner request 2026-12-07

Additional work outside the 150-hour statistical backlog. Owner selected light
surfaces, restrained blue and a guided journey. Findings, comparison and Lovable
brief: [ux-review.md](docs/architecture/ux-review.md).

| ID | Title | Depends | Acceptance | Status |
|---|---|---|---|---|
| UX.1 | Interactive UI comparison prototype | T2.12–T2.21 DONE, owner request | Separate entry/demo/workspace, no guest sidebar, guided stages and pt-BR synthetic report; desktop/mobile/browser/axe checks | DONE |
| UX.2 | Apply chosen entry/navigation/experiment UX in Next.js | UX.1, reviewed design | Session-aware shell and protected routes; contextual journey; EN/pt-BR, keyboard/mobile and real API/browser regression | TODO |
| UX.3 | Localized presentation of saved results | UX.2, T2.9 DONE | pt-BR conclusions/diagnostics/method labels; retain immutable raw results/provenance; deterministic interpretation and numerical/locale regression | TODO |

UX.1 is a standalone local comparison, not production authentication or analysis.
Lovable integration found but not yet connected; no Lovable build claimed. Local
prototype: docs/prototypes/ux-review; browser evidence: HANDOFF.md. Existing T3.1
working-tree implementation preserved; no production deployment or engine changes.

---

## Phase 3 — Advanced experimentation (≈150 h)

Owner authorized phase start2026-12-07. M2 is DONE: T2.1–T2.21 DONE and
GitHub CI 47857919627 passed engine/web/12-case Compose E2E. Detailed scope and
M3 exit criteria: [phase3.md](docs/planning/phase3.md). Prior phases remain
backward compatible; each statistical spec and validation grid precedes its code.

| ID | Title | Priority | h | Depends | Acceptance / tests | Status |
|---|---|---|---:|---|---|---|
| T3.0 | Phase scope, dependency order and M3 gate | P0 | 2 | M2, owner authorization | Complete backlog, explicit scientific/release gates; documentation links valid | DONE |
| T3.1 | A/B/n omnibus engine | P0 | 6 | T3.0, T1.5, T1.7 | ANOVA/Welch/Kruskal–Wallis AnalysisResult; assumptions, degeneracy, reference and null MC validation; multi-arm spec | DONE |
| T3.2 | A/B/n post-hoc families | P0 | 8 | T3.1 | Tukey–Kramer/Games–Howell/Dunn with declared families, adjusted p-values and simultaneous-vs-pointwise CI labels; reference/FWER MC | TODO |
| T3.3 | Equivalence and non-inferiority | P1 | 7 | T3.0, T1.4, T1.5 | Predeclared scale/margins/direction; TOST and NI with compatible CIs; boundary-null/reference/MC tests | TODO |
| T3.4 | Cluster-robust inference | P0 | 10 | T3.0, T1.5 | CR2 and wild cluster bootstrap spec; cluster-level assignment checks, few-cluster diagnostics, seeded reference/coverage/type-I validation | TODO |
| T3.5 | Ratio metrics with delta method | P1 | 6 | T3.0, T1.5 | Per-unit numerator/denominator covariance, denominator guards, declared estimand; analytic/reference and MC coverage | TODO |
| T3.6 | CUPED and regression adjustment | P0 | 8 | T3.0, T1.5 | Pretreatment-only covariates, explicit adjustment estimand/SE and singularity guards; reference, bias/coverage and variance MC | TODO |
| T3.7 | Bayesian conjugate binary model | P0 | 6 | T3.0, T1.4 | Beta-Binomial priors/posteriors, credible intervals, superiority/ROPE/loss; analytic/quadrature/reference validation | TODO |
| T3.8 | Bayesian conjugate continuous model | P1 | 6 | T3.7, T1.5 | Declared continuous likelihood/prior, posterior/credible intervals, superiority/loss; analytic and simulation validation | TODO |
| T3.9 | Optional PyMC dependency spike | P1 | 3 | T3.0 | Python3.12/NumPy compatibility + import isolation matrix; no heavy dependency in core/default public image | TODO |
| T3.10 | PyMC inference and diagnostics | P1 | 8 | T3.8, T3.9 | Lazy optional model, seed, chains, convergence/ESS/divergence gates, prior sensitivity and safe unavailable results; diagnostic/reference tests | TODO |
| T3.11 | Group-sequential design | P0 | 10 | T3.0, T1.3 | Predeclared information fractions, OBF/Pocock-style Lan–DeMets spending, correlated-look boundaries; reference and crossing MC | TODO |
| T3.12 | Always-valid sequential inference | P0 | 10 | T3.11 | Model-specific mSPRT and confidence sequences with explicit guarantees/support; optional-stopping MC and reference validation | TODO |
| T3.13 | Advanced simulation scenarios | P1 | 8 | T3.4, T3.6, T3.12 | Seeded clusters, seasonality, confounding/HTE teaching scenarios, repeated-look comparisons; MC uncertainty/workload budgets | TODO |
| T3.14 | Advanced run contracts/API/worker | P0 | 10 | T3.2–T3.8, T3.10–T3.12 | Versioned method-specific inputs/results, locked-plan compatibility, sequential state/audit, owner isolation, replay/export and bounded resources; real-PG/worker tests | TODO |
| T3.15 | Advanced frequentist/designer UI | P1 | 8 | T3.14 | Existing pages expose explicit A/B/n, TOST/NI, cluster/ratio/CUPED; quality/plan safeguards, EN/pt-BR and accessibility E2E | TODO |
| T3.16 | Bayesian and sequential UI | P1 | 10 | T3.14 | Functional Bayesian/Sequential pages, diagnostics/prior sensitivity and monitoring history; no p/posterior confusion; EN/pt-BR/E2E | TODO |
| T3.17 | Advanced Simulation Lab UI | P1 | 6 | T3.13, T3.14 | Existing lab exposes verified scenarios/uncertainty, clear synthetic labels, limits and E2E | TODO |
| T3.18 | Dataset license review and ingestion | P1 | 6 | T3.0 | Verify Fast Food/ab_data redistribution, manifests/checksums/mappings/notebooks; no redistribution if unknown, synthetic quality fallback | TODO |
| T3.19 | Excel/JSON ingestion | P1 | 6 | T3.0, T2.7 | Justified parser dependency, bounded supported formats, explicit schemas, same immutable upload/storage/security contracts; adversarial parser tests | TODO |
| T3.20 | M3 validation, documentation and release | P0 | 6 | T3.1–T3.19 | Full reference/MC report, compatible API/UI/replay/export, security/a11y/container gates and measured resource matrix; deploy only within owner authorization | TODO |

T3.0–T3.1 completed locally 2026-12-07. Acceptance/spec precedes implementation;
80 new unit/reference cases and6 fixed-seed fast/full null MC cases passed.
Full regression735 non-MC (core99%), API490 (90.21%), lint/format/types/imports/
OpenAPI green; final fast subset/evidence in HANDOFF.md. No new dependency,
API/UI integration or deployment. Next T3.2. Numerical report:
[Multi-arm validation](docs/reports/validation/multi-arm-2026-12-07.md).

---

## Phases 4–9 — epic-level (detailed at phase start)

| ID | Epic | Content | Est. h |
|---|---|---|---|
| T4.0 | E14 | Dependency spike EconML/DoWhy compatibility matrix | 4 |
| T4.x | E14 | Estimands, PSM, IPW, AIPW, DML; overlap/balance/sensitivity diagnostics; synthetic confounded benchmarks; Causal Inference page | 91 |
| T5.0 | E15 | Dependency spike (CausalML, scikit-uplift test-only, GBMs, MLflow, Optuna) | 4 |
| T5.x | E15 | Hillstrom + Criteo modelling; meta-learners; causal forest; Qini/AUUC in-house; leakage-safe splits; Optuna; MLflow registry; model cards; Uplift & Model Registry pages | 111 |
| T6.x | E16 | Criteo medallion in pandas/Polars/DuckDB/PySpark; Pandera; benchmarks; Databricks Free Edition notebooks; lineage | 75 |
| T7.x | E17/E18 | Business impact with uncertainty; scenarios; HTML/PDF reports; AI analyst (provider adapter, structured outputs, prompt versioning, guardrails, eval set, factuality tests, cost tracking) | 85 |
| T8.x | E19 | Assignment service, namespaces, mutual exclusion, flags, event ingestion, SDKs, privacy/retention, CineMatch integration | 100 |
| T9.x | E10 | Hardening, OTel, perf, docs site, case study | 55 |

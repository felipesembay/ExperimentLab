# Handoff

Last update: 2026-12-07 · Agent: Codex

## Current handoff — UX comparison (2026-12-07)

Owner disliked the frontend, specifically English results, confusing layout and
product sidebar before login; requested a Lovable-style comparison. Explicit
preference: light surfaces, restrained blue and a guided flow. This steers current
work to UX; T3.0/T3.1 uncommitted code/docs remain preserved without numerical edits.
Dependencies T2.12–T2.21 DONE. UX.1 DONE (comparison artifact); UX.2/UX.3 TODO.
Findings/production follow-up/Lovable brief: docs/architecture/ux-review.md.

Standalone source: docs/prototypes/ux-review/index.html + README. Local server
http://127.0.0.1:13100, process session 2083. Entry has no product sidebar;
explicit separate synthetic demo; workspace navigation Home/Experiments/Data;
Plan→Data→Validate→Results, Portuguese report with expandable technical detail.
No real login, credential collection, upload, analysis, persistence or outbound
requests. Numbers exactly match existing validated synthetic binary fixture
(control 20/100, treatment 30/100, difference 0.10, Wald 95% CI [-.01921995485894243,
.21921995485894238], p=0.10247043485974941). Inconclusive/exploratory; no fabricated
quality pass/business results or rollout recommendation. Raw provenance retained.

Verification: `node /tmp/experimentlab-ux-check.cjs` passed 5 actual Chromium/axe
states: entry-desktop, workspace-desktop, results-desktop, results-mobile,
entry-mobile. WCAG2A/AA/2.1A/AA zero violations, no horizontal overflow,
entry/logout hide navigation, explicit demo, four-stage form flow, exact fixture
values, modal/Escape/mobile keyboard checks; 0 JS errors/external requests.
Evidence/screenshots: .local/ux-review (Git-ignored), log /tmp/experimentlab-ux-check.log.
No Python/Next runtime/engine edits or dependencies: full backend gate not repeated.
Orca selected executable unavailable: `orca-ide: command not found`; used explicit
Chromium fallback and xdg-open for local preview instead of another Orca executable.

Plugin-management skill found/suggested Lovable, not connected at preparation;
no project creation, credit consumption, external sync or publication performed.
User can connect it to create a second visual proposal with the saved brief.
Do not claim the local prototype came from Lovable. Existing public services and
Phase3 numerical work unchanged. Next: owner compares visual direction; apply the
chosen UX incrementally in existing Next.js, then localize report presentation
without overwriting immutable saved results. Preserve auth/API ownership guards;
hiding menu links alone is insufficient. No commit/push/deployment this turn.

## Previous handoff — Phase 3 / T3.0–T3.1 completed (2026-12-07)

Owner authorized starting the next phase. M2 DONE; final CI 47857919627 passed
engine/web/12-case Compose E2E (confirmed this turn). T3.0 DONE: TASKS now has
21 tasks T3.0–T3.20,150 estimated hours, dependencies and acceptance criteria;
sequence and M3 scientific/software/release gate in docs/planning/phase3.md.
Local Markdown links and task-count/effort consistency checked with Python.
Phases 4–9 remain epic-level until their own starts.

T3.1 DONE locally: engine `one_way_anova(groups, equal_variances=False)`
(Welch default, classical explicitly selected) and `kruskal_wallis(groups)` return
AnalysisResult. Named/ordered independent arms, counted excluded NaN, no flattening
of multidimensional observations, finite-input guards, both F df and explicit
mean/rank assumptions. Zero-variance/non-finite mean inference and all-tied ranks
are unavailable with warnings, never silent method switching or fabricated p=1.
No pairwise effect/lift/CI/practical verdict from an omnibus test. Spec and fixed
MC seeds 301/302/303 were written before implementation/tests; protocol tolerances
unchanged. R32–R34 verified official SciPy/statsmodels docs (docs/references.md).
No new dependencies, schema/contracts, API/UI/decision integration or deployment.

Actual verification:
- `uv run pytest packages/core/tests/unit/test_multi_arm.py packages/core/tests/reference/test_multi_arm_reference.py -q`
  →80 passed 1.93 s. Same-formula SciPy/reference/formula agreement rtol1e-10,
  atol1e-12, F=t² two-arm reduction, ties, skewness, missing counts, invalid inputs,
  degeneracy, JSON round trips, arm-order and Hypothesis scale/translation checks.
- `uv run pytest packages/core/tests/montecarlo/test_multi_arm_mc.py -q --junitxml=/tmp/t31-mc.xml -o junit_family=legacy`
  →6 passed 70.68 s, fast4k/full20k per3 predeclared independent-null scenarios.
  Full rejection rates: classical 0.05180, Welch 0.04805, rank 0.05405, all within
  [0.04537669,0.05462331]. Report: docs/reports/validation/multi-arm-2026-12-07.md
  and JSON (seed/MCSE/versions/source SHA256/hardware). All observations synthetic;
  fast/full share a prefix, not independent experiments; no new validity regime
  claimed. Working-tree hashes honestly identify implementation on base e847222.
- `TEST_DATABASE_URL=<owned disposable PG16 URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  →lint/format229files, strict mypy104,3 import contracts/OpenAPI drift clean;
  735 non-MC passed 98.75 s (core99%, multi_arm97%); API490 passed 95.69 s,
  coverage90.21% (unchanged gate80%). Fast MC 12 passed 31.44 s; complete make check exit 0.
  Log /tmp/t31-check.log. Existing upstream Starlette TestClient warning retained.

Owned disposable PostgreSQL16 container experimentlab-t31-validation
(8b3092a46eff2fbc4366f0437638312ecb2232466fcd1a4394a4eaf659d85298),
loopback32769, used only for validation and stopped after the passing gate. No public mutation,
commit/push or deployment in this turn. Next: T3.2 post-hoc families; requires
its own prior spec/verified references and FWER/reference validation. API/UI
integration stays T3.14 onward; public service continues the Phase2 build.

## Previous handoff — T2.20/T2.21 completed + synthetic testing data (2026-12-07)

Both tasks DONE. T2.20 public-request instance handover k66s2 → rvjkn verified
session/result/private-S3 persistence and exact source/lock/dependencies/p-value.
Owner authorized Free publication and requested finishing T2.21 then3 synthetic
frames. Task dependencies were DONE; acceptance: docs/architecture/curation.md.

T2.21 published: commit df559ad seeded3 catalog entries/immutable mappings twice
without duplicates: CC0 Marketing full588,101 rows, deterministic100k sample
(PCG64 seed20261207), dedicated400-row synthetic reference. License/source checksum
preflight passed. Cookie Cats/ab_data rows were not redistributed. Two genuine
saved synthetic worker reports remain immutable historical df559ad snapshots.
EN/pt-BR Overview renders them; bounded GET/auth/demo exposes no profile/storage
URI, anonymous private run routes remain401, public mutations stay closed. No
new dependency/migration/method/tolerance changes. Real README aggregates remain
exploratory with unknown intended allocation and post-treatment limitations.

The initial seed's second job recovered on attempt2 after a real512MiB OOM,
Render event evt-dcbcu18jo6nc73dj96ig at15:21:41 UTC. Fenced publication loads
numerical validation into the parent. Fix4b82212 recycles the public worker
supervisor after each claimed job (--max-jobs1); API stays running, native default
unchanged, unexpected exits still fail, fences/checks/deadlines remain intact.
No historical result or failed attempt was overwritten. New Render deployment
dep-dcbd4pbm8hqs73f60vsg LIVE15:38:14 UTC; two consecutive public synthetic jobs
passed on attempts[1,1] with exact current source/lock/commit/dependencies and
engine p-value agreement (rtol1e-10/atol1e-12). No subsequent OOM event observed.
Private evidence: .local/deploy/public-worker-evidence.json. Public catalog smoke
verified3 previews/mappings,2 saved reports and EN/pt-BR with zero browser errors;
private evidence/screenshot: .local/deploy/curation-state. Frontend staysdf559ad,
backend4b82212; curated reports intentionally retain their original provenance.

Verification commands/results:
- `TEST_DATABASE_URL=<disposable PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`:
  653 non-MC (95.01s), API488 (90.21% coverage;92.25s), fastMC9 (19.88s), strict
  mypy103/import contracts/OpenAPI/lint/format passed; /tmp/t221-worker-final.log.
- `pnpm --dir apps/web check`:302 tests/22files, build/lint/format/types passed;
  /tmp/t221-web-final.log. CI47851430010 passed engine/web/12-case Compose E2E.
- `TEST_DATABASE_URL=<same disposable PG16> PYTHONPATH=apps/api/tests_db UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest -p conftest deploy/resource_check.py -s`:
  two100k-row real-image jobs under512MiB/no-swap/0.1CPU; attempts[1,1], zeroOOM,
  peak499,265,536 bytes (~476.14MiB),1passed302.06s; /tmp/t221-sequential-memory.log.
- `node /tmp/t221-public-check.cjs`: public read-only/browser/provenance/p-value
  checks passed; /tmp/t221-public-check-final.log. Async catalog assertion waits
  for rendered content. `/tmp/t221-live-worker-check.py` passed2 public jobs.
- `uv run pytest apps/api/tests/test_synthetic_testing_data.py -q`:2passed1.01s,
  reproducibility, intended DQ failures,6 real parser round trips, pandas loader
  and ZIP. Ruff check/format clean for both new source files.
- `uv run python scripts/generate_synthetic_data.py`: exported5000 binary,4000
  continuous and1010 intentionally invalid quality rows; CSV+Parquet+ZIP+manifest+
  pandas loader at data/synthetic/platform-tests. All explicitly synthetic, seed
  20261207; raw outputs Git-ignored. Guide: docs/datasets/synthetic-testing.md.

Operational credentials remain .local/deploy (ignored0700/0600), never in Git,
frontend or reports. Render CLI config .local/deploy/render-cli; temporary CLI
/tmp/experimentlab-render. Temporary cloud smoke fixtures cleaned separately from
the permanent curated workspace; append-only audit retained. No paid resources,
keep-awake tasks or automatic upgrades. Phase2 complete; await owner direction
before Phase 3. Owned disposable PG16 container stopped after verification. Final CI 47857919627 passed all three jobs (confirmed at Phase 3 start).

## Previous handoff — Phase 2 / T2.20 (completed 2026-12-07)

**DONE: deployed; public reads verified on the replacement API instance.** Public frontend:
https://experimentlab-six.vercel.app (EN and pt-BR). Backend process health:
https://experimentlab-api-df71.onrender.com/api/v1/health. Other direct backend
routes require authenticated proxy transport and return403 unsigned.
Application deployment commit: `2f73f54a2cd20f94355ac2a29a79bb0c65a0fe0f`.
Authorship: Felipe Sembay/GitHub noreply, no AI coauthor trailer.

Owner requested T2.20 with T2.19 DONE; read repository state/tasks/spec and relevant
ADR0007/0008, cost/auth/database/jobs/storage/web documents. Acceptance established
before implementation in docs/architecture/deployment.md. Owner explicitly
approved Vercel local authentication/Hobby publication, Render Free + Neon Free,
authorized Render CLI, and confirmed its workspace is Hobby with no payment method.
No paid plan, card, R2 subscription or Cloud Run billing activated.

### Delivered
- Runtime Next Node proxy with HTTPS/secret required on Vercel, authenticated
  platform client IP, application-cookie/header allowlists, safe redirects,
  25-second upstream deadline and generic failures. Secure/HttpOnly same-origin
  cookies and exact CSRF/Origin checks preserved. Hosted4MiB/native21MiB body caps
  preserve the native20MiB upload allowance. No frontend DB/session/S3 credentials.
- Demo API rejects unsigned/forged direct access except health; public registration
  and uploads closed. Actual capabilities/limits drive EN/pt-BR UI. PostgreSQL
  transaction lock enforces global defaults2 pending and20 jobs per rolling24h,
  including completed/failed jobs. Demo caps100k analysis rows/2k resamples and1k
  simulation replications/1M generated units; native limits/methods unchanged.
- Non-root combined API/worker public image, verified TLS configuration, private
  durable S3, explicit build/lock provenance, no startup migrations/keep-awake pings.
  Numerical imports deferred into the isolated calculation child after a measured
  eager-layout OOM. No engine formulas, reference tolerances or dependencies changed.
- Public deployment runbook, Render Free blueprint, credential exclusions and
  repeatable local image resource probe. T2.21 curated seed remains TODO; the
  deployed catalog has no fabricated/public seed. Anonymous power/docs work now.

### Actual provider configuration
- Vercel Hobby account felipesembay91-9271/workspace felipes-projects-cdb65267;
  project prj_uMRhNOYhrHMmnigTkBkGSJ35A4cJ, Next/Node22, root apps/web with
  outside-root authored method docs. Production dpl_AYh44HmVn2Sgu7CGeTh2f8yenED3
  READY. Pinned pnpm/Corepack/frozen install; only proxy/backend-origin settings
  sent to frontend. Local project link is Git-ignored.
- Render Hobby/no card confirmed by owner; service srv-dc9nabuk1f9s73ffn7s0,
  plan free/one instance/Oregon, autodeploy off. Deployment dep-dc9nac6k1f9s73ffndhg
  live at the application commit. Combined API and worker; no paid worker/disk/DB.
- Neon Free organization is Vercel-managed. Direct project creation was rejected;
  Marketplace free_v3 explicitly selected, no frontend connection/env pull and
  Auth/Realtime disabled. Existing unrelated projects preserved. New database
  store_v1xEu7LFdJ3cLi66 / cold-wind-87864732 (Oregon): managed PostgreSQL18.7,
  six Alembic upgrades passed over verified TLS. SQL-created runtime login has
  membership only in experimentlab_app; no privileged flags, schema CREATE or
  audit UPDATE/DELETE. Migration owner credentials never sent to runtime.
- Oregon has no Neon S3 support; separate Free object resource store_4PGrd5uA2nNejlNj /
  cold-rice-16080618 in Ohio, branch br-young-smoke-besyuaiu, private bucket
  experimentlab-private. Its default database is unused/not polled. Runtime
  storage:read credential; separate operator storage:read+storage:write credential
  for idempotent verification. No object keys/secrets in Git or public responses.
- Operational credentials are private files under Git/build-ignored .local/deploy
  (directory0700/files0600); CLI auth is isolated under task-owned /tmp directories.
  An initial credential-use auto-review rejection was resolved by explicit owner
  authorization. No current approval/access block remains.

### Verification evidence
- `TEST_DATABASE_URL=<owned disposable PG16> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  after final worker change →exit0:649 non-MC (103.45s), API484 (100.44s),91.33%
  coverage, fastMC9 (23.08s); strict mypy98,3 import contracts, lint/format/OpenAPI clean.
- `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →exit0:299 tests/21files, lint/format/types and standalone production build.
- `PAGES_E2E_CHANNEL=chromium UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run python scripts/check_pages_e2e.py`
  →exit0:11 real PostgreSQL/API/worker/production Next/Chromium flows (3 analysis,
  5 product,3 tracking); verifies the actual Node proxy path.
- `PYTHONPATH=apps/api/tests_db uv run pytest -p conftest deploy/resource_check.py -s`
  →1 passed (197.62s incl cold startup): actual image API-enqueued z-test/worker
  on100k explicitly synthetic rows,512MiB/no swap/0.1CPU; cgroup peak484,929,536
  bytes (~462.46MiB), HTTP health/result/provenance verified. One workload only,
  not a general capacity benchmark or guarantee for every admitted input/method.
- Actual Neon TLS/Alembic/runtime role checks →passed on managed PG18.7; native
  regression remains PG16. Actual S3 adapter →conditional/idempotent publication,
  verified read,412 overwrite rejection and403 runtime write rejection passed.
- `node /tmp/t220-public-smoke.cjs` →exit0 against the actual public URLs using
  managed Chromium: EN/pt-BR notices, authored validation document, anonymous power
  calculation, capabilities, forged forwarding rejection/overwrite, Secure/
  HttpOnly/SameSite cookie, closed registration/uploads and CSRF/Origin403 checks;
  real synthetic API→PostgreSQL→worker→private S3 analysis succeeded.
- Owned Render restart API →200; worker_started on new instance g2nf2 confirmed
  at02:32:30 UTC (earlier instance xkdxx at02:23:05 UTC). Then
  `node /tmp/t220-public-smoke.cjs --resume` →exit0: pre-restart cookie/session,
  succeeded result and private S3 preview survived. Exact commit/source/lock/
  dependency fingerprints match local source/lock. Synthetic p-value agrees with
  validated engine under protocol rtol1e-10/atol1e-12, unchanged.
- `gh run view 47467007287 --repo felipesembay/ExperimentLab --json status,conclusion,jobs`
  →completed/success: engine, web and12-case Compose E2E all passed.
  https://github.com/felipesembay/ExperimentLab/actions/runs/47467007287
- Owned synthetic cloud identity/inputs/job/unreferenced Parquet removed after
  smoke; append-only audit retained. Test session file removed. Owned disposable
  PostgreSQL validation container stopped/removed; other services preserved.

### Final handover proof (2026-12-07)
- `uv run python scripts/check_deployed_smoke.py --origin <public frontend> --workspace <owned workspace> --service <owned service> --state <private synthetic fixture> --expected <private fingerprints> --render-config <private CLI config> --evidence <private evidence> --restart` →exit0.
- The same secure session read the original succeeded synthetic run and private
  S3 preview; exact commit/source/lock/dependencies and p-value tolerances passed.
  Its public request ID was traced to replacement API instance rvjkn, distinct
  from k66s2 before restart. The initial Dec4 resume had reached the old instance
  during rolling handover; this final test resolves that verification gap.
- Render authentication renewed through its official browser flow and now kept
  in Git/build-ignored .local/deploy/render-cli (not an ephemeral /tmp directory).

### Findings and limits
Initial eager-import combined process layout was OOMKilled at512MiB; deferred
worker imports fixed the measured case. An intermediate host-enqueued resource
probe correctly rejected host3.12.13/image3.12.16 provenance mismatch; final probe
enqueues through the image API, without weakening fingerprints. Public synthetic
fixture .invalid email was rejected by existing validation; corrected only that
fixture to reserved example.com. Next Cache Components rejected redundant runtime
segment config; removed it and repeated the frontend gate. Operator S3 read scope
is necessary for idempotent verification; explicitly supplied alongside write.
No errors hidden, formulas changed, tests skipped or numerical tolerances relaxed.

Free services can sleep and hit quotas; no availability/performance guarantee or
keep-awake traffic. Public forged-header/security checks passed; distinct public
client-IP buckets were not exercised from two Internet egress networks (real-PG
and T2.19 gateway tests cover separate clients). Curated public data is T2.21;
Cookie Cats licensing restriction remains unchanged. Next task: T2.21.

## Previous handoff — Phase 2 / T2.19 (2026-12-04)

Owner requested Docker Compose/E2E/CI. Read state/handoff/tasks/spec, database/auth/
web/queue contracts, ADR0005/0007/0008 and bundled Next standalone/tracing guidance.
Dependencies T2.15–T2.18 DONE. Acceptance defined before implementation in
[compose.md](docs/architecture/compose.md). Preserve prior local work; no remote
publication/deployment authorized or inferred. No new runtime libraries/methods.

### Delivered
- `compose.yaml`: PostgreSQL16, one-shot restricted-role/Alembic initialization,
  API and worker sharing one frozen Python3.12 image, non-root standalone Next16/Node22
  web runtime, same-origin non-root Nginx gateway. Only gateway loopback port
  published. Separate frontend/ingress/backend networks; API/worker never receive
  migration credentials. API/worker/gateway read-only roots with bounded tmpfs;
  API writable objects and worker read-only shared objects. DB/objects persist.
- `scripts/compose_setup.py` creates/preserves3 random local file secrets in a0700
  directory, readable in explicitly authorized non-root containers; no `.env`
  modification. Git/build context excludes generated secrets, nested credentials,
  datasets and artifacts. Actual Git SHA required; source hash captures dirty
  package code independently. No default shared passwords baked into images.
- `docker/runtime.py`: separated credentials/URL escaping, existing role privilege/
  membership checks, bootstrap and idempotent Alembic upgrade. No downgrade/drop.
  API discovers exact gateway IPv4 peer(s) at startup; gateway overwrites forwarded
  headers, no wildcard trust. Gateway service-start/API discovery order avoids
  circular health dependency. Readiness covers DB schema access and HTTP routes;
  worker process readiness is separately proven by real jobs, not a fake heartbeat.
- Standalone web image copies pnpm policy before frozen install and includes fonts,
  static assets and traced method docs in original monorepo layout. No dev install
  in runtime. Docker base tags/tooling and operation are documented in compose.md.
- `scripts/check_compose_e2e.py`: random owned project/secret directory/volumes,
  builds actual images, `up --wait`, repeated migration/runtime restriction checks,
  forged-forwarding rejection plus distinct genuine-client rate buckets. Separate
  test override raises request/login quotas; counters reset only in its fresh DB.
  Runs11 existing browser flows and1 explicit restart-recovery case: stop worker,
  enqueue synthetic run, restart DB/API, retain session/queue, resume worker and
  compute using persisted object/seed. Always redacts logs and removes own resources.
- CI retains engine/API/web gates and adds dependent Buildx/managed-Chromium
  container E2E with7-day failure artifacts. Official checkout/setup-node/pnpm/
  setup-uv action runtimes updated; uv pinned0.11.7. Workflow syntax checked locally;
  no remote run or published image is claimed. Make compose-setup/compose-e2e added.

### Verification evidence
- `TEST_DATABASE_URL=<owned disposable PG16> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  →exit0: ruff/format, strict mypy97,3 import contracts,640 non-MC passed (106.23s),
  API475 passed (94.89s),91.19% coverage (80% gate), fastMC9 passed (21.47s),
  OpenAPI drift clean.6 new secret/runtime startup safeguard tests passed.
- `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →exit0: lint/Prettier/types,290 Vitest tests/20files, standalone production build.
- `DOCKER_BUILDKIT=0 COMPOSE_BAKE=false python scripts/check_compose_e2e.py`
  →Chrome:3 analysis (39.8s),5 product (9.5s),3 tracking (26.1s),1 recovery (21.5s)
  passed against images. Runtime privileges/IP spoof checks and repeated migration
  passed. No app source mount used. Owned test stack cleaned in finally.
- `PAGES_E2E_CHANNEL=chromium DOCKER_BUILDKIT=0 COMPOSE_BAKE=false python scripts/check_compose_e2e.py`
  →managed Chromium revision1255:3 analysis (37.1s),5 product (7.6s),3 tracking
  (25.4s),1 recovery (21.4s) passed. This matches CI browser installation. Initially
  the local managed-browser cache had an older revision; installed the exact
  Playwright revision, retained all checks and repeated the complete suite.
- Separate normal `docker-compose up --build --detach --wait` without test override
  in an exclusively owned temporary project →exit0; API health and packaged method
  reader200 verified. This stack was removed afterward, preserving other services.
- Official actionlint1.7.12 archive SHA256 verified against release checksums;
  `/tmp/experimentlab-actionlint .github/workflows/ci.yml` →exit0. Final diff/format
  clean; root Docker Compose config validates. Local Compose v2.38.2 standalone
  available; CLI plugin/Buildx absent, so legacy builder used locally. CI installs
  Buildx and uses its normal builder. No global Docker tooling modified.
- Real startup exposed and fixed: pnpm policy missing from install layer, unquoted
  tmpfs commas in YAML, Nginx default temp dirs on a read-only root. Policies and
  root restrictions were preserved. Transient502/connection-refused logs during
  intentional restart are expected and recovered by the test; no error masked.

### Operation / next
T2.19 DONE. Quickstart: `python3 scripts/compose_setup.py`; export actual
`EXPERIMENTLAB_GIT_SHA=$(git rev-parse HEAD)`; `docker compose up --build --wait`
(or standalone `docker-compose`). URL http://localhost:8080; COMPOSE_PORT overrides.
`down` preserves manual DB/object volumes and generated secrets for later startup.
Do not treat secret regeneration as rotation. Restart API with a recreated gateway
so its trusted peer list refreshes. Local Docker NAT can group host client IPs;
public proxy/TLS/cookies/provider checks remain T2.20. No curated seed (T2.21),
privacy lifecycle completion, cloud resources, push, public deployment or remote
GitHub CI run this turn. Existing T2.15–T2.18 changes remain local and preserved.
Next T2.20 requires explicit owner deployment authorization and provider verification.

---

## Previous handoff — Phase 2 / T2.18 (2026-12-04)

Owner requested T2.18. Read continuity/task/spec, T2.11 history/replay/export and
session contracts, statistical conventions/frequentist/interpretation/validation,
ADRs0001/0008/0009, web AGENTS and installed Next page/Markdown/proxy/tracing docs.
Dependency T2.11 DONE. Acceptance defined before implementation in
[tracking-pages.md](docs/architecture/tracking-pages.md). Existing T2.15–T2.17 local
work preserved. No new remote publication/deployment inferred.

### Delivered
- EN/pt-BR `/history`: newest-first20-row paging, owned experiment/status/type
  filters and refresh,2…10 ordered selections across filters/pages, server-owned
  input differences and exact-output metadata. Account-keyed state/query scopes;
  quality-first RunReport details and side-by-side reports. No pooled estimate,
  new test or independent-replication claim. Pending/failed/empty/errors explicit;
  active detail/comparison polling stops at terminal states/read errors.
- Existing replay endpoint accepts an empty object, no overrides/retry. New run is
  loaded/polled and history refreshed. Successful-only JSON/CSV/Markdown downloads
  retain original bytes/contracts, labels and provenance. Cookie/no-store transport,
  repeated query keys preserve selection order, media/1MiB checks, safe UUID-only
  filenames, URL revocation and surfaced failures. No source-row exports.
- Public `/documentation` + method detail routes:9 allowlisted authored Markdown
  specs/reference file, source SHA-256, locale-aware included links, GitHub fallback
  for other repository links. English source labelled; no invented translation or
  changed statistical claims. react-markdown10.1.0/remark-gfm4.0.1 justified for safe
  CommonMark/GFM tables/lists/code; no HTML/MDX/images or unsafe URL schemes.
  Heading anchors and keyboard-scrollable tables/code. Monorepo tracing includes
  source docs; preserve apps/web working directory with docs two levels above.
- `/settings`: hydration-safe persisted browser light/dark/system, EN/pt-BR route
  navigation, real account identity/expiry, existing current-session logout and
  explicit confirm/cancel for all-session revocation. Private query cache cleanup;
  another isolated browser session loses access. Account email wraps on mobile.
  Preferences are not claimed to sync across devices. No invented profile/reset,
  OAuth/deletion/retention API controls. Existing NFR06 lifecycle work remains.
- Found/fixed a Next streaming issue during final review: unknown docs rendered
  not-found UI with HTTP200. A narrow locale-proxy allowlist guard now rewrites to
  localized404 with explicit HTTP404 before streaming; dotted/encoded/extra-segment
  cases covered. Kept the browser HTTP-status assertion; no tests weakened.

### Verification evidence
- `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →exit0; ESLint0 warnings, Prettier, route types/TypeScript,290 tests/20files,
  production Next build passed.54 additional frontend cases versus T2.17.
  Rebuild/E2E uses the same final proxy and file-tracing configuration.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run python scripts/check_pages_e2e.py`
  →11 passed:3 analysis,5 prior product,3 tracking/docs/settings. Real disposable
  PG16 migrations/runtime role, API+worker+Chrome; source→replay→all3 downloaded
  formats, matching/different-input comparisons, filters and logout isolation;
  original method tables, recorded validation failures and local reference links;
  persisted theme, locale/pt-BR/mobile/axe and cross-session revoke; HTTP404 checked.
  Browser errors absent in new checked flows. Services cleaned by runner.
- `TEST_DATABASE_URL=<owned disposable PG16> UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests_db/test_run_history.py apps/api/tests_db/test_auth.py apps/api/tests/test_result_exports.py -q`
  →47 passed (22.33s), including actual worker deterministic/bootstrap/permutation
  replay and ownership/session/export contracts. Test PG stopped/auto-removed.
- `uv run ruff check .`, `ruff format --check .`, `mypy` (97 files), `lint-imports`
  (3 contracts), `scripts/export_openapi.py --check`, `git diff --check` clean.
  No new backend route/schema, engine formula or statistical tolerance changes.
- Existing peer warnings (ESLint10 vs old plugin ranges, Node20 types vs Vitest5)
  predate Markdown deps; no new Markdown peer issue. Existing Starlette TestClient
  deprecation retained. No tests skipped or errors hidden.

### Next and limits
T2.18 DONE. Next: T2.19 Docker Compose, integrated E2E smoke and CI extension.
Preserve source docs in web runtime/container layout (monorepo tracing configured).
No deployment; T2.20 requires owner authorization. No commit/push this turn.
T2.15–T2.17 prior local changes remain intact. No real data or credentials added.

---

## Previous handoff — Phase 2 / T2.17 (2026-12-04)

Owner requested the next task, T2.17. Read state/handoff/task/spec and relevant
quality/frequentist/interpretation/validation specs, queue/reporting ADRs and web
instructions. Dependencies T2.9/T2.14 DONE. Acceptance defined before implementation
in docs/architecture/analysis-pages.md; existing engine simulation adapter scope in
docs/statistics/simulation-lab.md. Preserve the pre-existing T2.15/T2.16 local work.
No new remote publication or deployment inferred from this task request.

### Delivered
- Authenticated EN/pt-BR `/quality` and `/analysis` pages: paginated owner-scoped
  experiment/plan and dataset/version/mapping selectors; explicit per-metric
  methods, resampling/CI/seed/optional alpha/pre-treatment declaration; real queue
  POST, saved-run UUID load and polling. Polling stops on terminal states/errors;
  read failures have retry, writes have no automatic retry.
- Quality before inference; invalid/observational/exploratory/confirmatory and
  synthetic statuses retained. Raw vs adjusted p-values remain separate; pointwise
  intervals, practical categories, assumptions, limitations, missing outcomes,
  deterministic interpretations, family metadata/full contracts/provenance visible.
  Existing plots only for finite compatible additive CIs; binary rates use engine
  arm means. Odds ratios/ranks are not plotted as mean differences; rank CIs label
  their separate Hodges–Lehmann shift assumption. Missing/unbounded bounds explicit.
  No ship/release control. Significant-digit formatting prevents tiny effects/rates
  being rounded to zero; existing chart defaults preserved.
- `/simulation`: seeded binary, continuous normal/lognormal/Poisson Welch/Student,
  and educational invalid unadjusted peeking scenarios. Strict combined budgets,
  explicit generator-specific fields; synthetic/non-confirmatory warnings, MC SE,
  reference targets/validation bands, notes and provenance. Continuous RMSE omitted
  because the engine does not supply it. No browser statistics or new method.
- Minimal authenticated POST/GET `/api/v1/simulations` adapter; actual16KiB JSON
  cap; finite/strict/discriminated request checks, sample/look/test budgets, shared
  pending-job cap. `simulation.run` uses existing worker with n_jobs=1,300s hard
  deadline and one attempt. Frozen request/build/lock/source hashes; runtime drift
  fails permanently. Result identity/finite rates/nonnegative RMSE/ordered bands
  validated within existing live lease fence; compact jobs.payload+audit publish
  atomically,64KiB cap. Owner-scoped reads never expose lease tokens. No schema,
  new dependency, engine numerical or tolerance changes. OpenAPI/TS regenerated.
- Real E2E runner now starts the actual worker with API-matching explicit build and
  lock. Independent spec files reset auth-limit counters only in the runner's own
  freshly created disposable DB; production CSRF limits remain unchanged. Cleanup
  removes only owned services. Mobile simulation table and JSON blocks keyboard
  focusable; actual WCAG/contrast checks pass.

### Verification evidence
- `TEST_DATABASE_URL=<owned disposable PG16> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  →ruff, formatting, mypy97 files,3 import contracts,634 non-MC passed (102.16s),
  API469 passed (90.72s),91.13% coverage (80% gate), fastMC9 passed (22.93s),
  OpenAPI drift clean. Full gate preceded final extra RMSE/band publication guards.
- Final guard verification, same disposable DB:
  `uv run pytest apps/api/tests/test_simulations.py apps/api/tests_db/test_simulation_jobs.py -q`
  →32 passed (7.47s), including matching seeded core output for all three scenarios,
  invalid/budget boundaries, treatment rare-count notes, CSRF/body/build/capacity,
  owner/anonymous/foreign reads, actual worker, malformed output, stale lease and
  atomic audit rollback. Final ruff/mypy/format/import/OpenAPI checks clean.
- Final full web gate:
  `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web check`
  →exit0: lint, Prettier, route types/TypeScript,236 Vitest tests/15files and
  production build passed (12 new cases). Actual engine-generated synthetic test fixture
  uses counts20/100 vs30/100 and arange(30) vs arange(30)+2, bootstrap1000/seed42,
  simulation100/seed42. No raw data committed.
- `uv run python scripts/check_pages_e2e.py` →production build passed,3 new browser
  cases passed (21.0s),5 prior cases passed (7.3s). Real PG16 migrations/runtime
  role, cookies/CSRF, API, worker, Chrome, real SVG, axe/contrast, pt-BR/mobile.
  Quality-only and confirmatory runs agree with API; polling stops; conflicting
  synthetic assignments + explicit method override remain exploratory; Monte Carlo
  summaries and combined-budget rejection verified. No JS errors in checked flows.
- Earlier standalone Next compilation attempts encountered the environment's
  local-port restriction/cache failure; the isolated runner and final full web
  gate both built successfully with an explicit local API origin.
  No numerical tolerances, tests or security limits were relaxed. Test setup was
  corrected to PUT mapping and use the documented invalid assignment threshold.

### Boundaries / next
- T2.17 DONE. Next: T2.18 history/compare, rendered method documentation, settings.
  T2.19 Compose/CI and T2.20 deployment remain pending; no public deployment.
- API/worker require identical explicit build/lock/source, as for analysis jobs.
  Basic simulations are educational/synthetic; no valid sequential stopping rule,
  full Phase 3 simulation suite or unsupported coverage statistic is implied.
- Existing T2.15/T2.16 changes remain local and preserved. No commit/push performed.

---

## Previous handoff — Phase 2 / T2.15–T2.16 (2026-12-04)

Owner requested implementation of both tasks. Starting HEAD2c696b7 contains the
previous owner-authorized publication of T2.6–T2.14. Read state/handoff/task/spec,
upload/auth/experiment/power contracts, power/interpretation/validation specs,
ADR constraints, apps/web/AGENTS and installed Next page/streaming documentation.
Dependencies T2.7/T2.14 and T2.8/T2.10 DONE. Acceptance defined before implementing
in docs/architecture/product-pages.md. No remote push/deploy inferred for new work.

### Delivered
- Locale-aware `/` Overview with account registration/login/logout, real workspace
  links and paginated owned experiments. `/status` retains existing diagnostics.
- `/datasets` catalog, license/classification, authenticated CSV/Parquet multipart
  upload; `/datasets/[id]` metadata/hash/version selection, safe bounded previews,
  owner-only explicit roles/treatment labels/pre-treatment declarations and immutable
  mapping history. No inference or automatic cleaning from preview data.
- `/experiments` complete ExperimentPlan fields, primary/secondary/guardrail metrics,
  control/allocation validation without normalization, method/sidedness/correction,
  optional population/criteria/dates/stopping rules; create/draft edit, reasoned
  new versions, saved-hash lock, historical plans and API-computed diff. Rejected
  stale saves retain inputs. Locked plans read-only until explicit version creation.
- `/power` historical assumptions, proportions/means n/power/MDE, allocation,
  multi-arm correction/heuristic, cluster sizing, API power/effect/size/traffic curves,
  duration and full result/assumption/warning/input metadata. No JS solver or
  observed-result input. Fractions/relative/metric-unit axes explicit; per-point
  curve warnings promoted above charts. Sensitivity explicitly two-arm/unclustered.
- Shared labelled accessible controls, EN/pt-BR messages, cookie/CSRF-aware writes,
  browser-generated multipart boundaries, encoded paths/queries, no automatic
  write retry or credential/token persistence. Workspace query scopes include
  session identity; login/logout cancel/remove caches and clear entered credentials.
- Integration fixes: runtime route hooks inside Suspense for dynamic Next routes;
  hide duplicate renderer SVG semantics under the named host, primary-button hover
  preserves the opaque AA-tested fill, new form boundaries use tested contrast.
- Adaptive significant-digit effect formatting prevents positive MDE values such
  as0.005/1e-12 from displaying as zero in axes/data tables. Existing defaults
  remain unchanged for other charts; numeric requests/results are never modified.
  Regression checks cover both locales and the actual power-vs-effect data table.
- Only new dependency @playwright/test1.65.2 (dev), justified by E2E acceptance;
  no existing runtime versions, API schema, core formulas or tolerances changed.
- scripts/check_pages_e2e.py boots a fresh no-volume PG16, runs migrations as owner,
  serves API under app role with temporary session/storage, builds/serves real Next,
  runs Chrome tests and cleans only its own services. --preview retains an empty
  disposable workspace until interrupt; SIGTERM/Ctrl+C cleans it. Local-only
  Playwright config refuses remote base URLs. make web-e2e/web-preview added.

### Verification evidence
- `pnpm --dir apps/web check` (authorized loopback access): exit0, lint/format,
  typegen/tsc,224 tests/14 files (2.65 s) and production locale/dynamic routes built.
  Log:/tmp/t215-web-final.log. Original chart SVG snapshots remain unchanged.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run python scripts/check_pages_e2e.py`
  exit0:5 E2E passed in 7.6 s. Real upload/preview/mapping and SPA logout privacy;
  hashed pre-registration/lock/new version/diff; visitor API-equivalent power,
  means/inversion/multi-arm/cluster sizing and actual SVG curves; mobile pt-BR;
  invalid allocation, missing-CSRF403 and actual second-editor stale-hash409
  preserving the form. Populated explorer/power/conflict page axe includes contrast.
  Log:/tmp/t215-e2e-final.log. All test accounts/uploads/plans labelled synthetic.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache make lint typecheck imports openapi-check`
  exit0:190 Python files formatted, strict mypy92files,3 import contracts kept,
  OpenAPI current. Log:/tmp/t215-python-final.log.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests -q`
  with loopback permission:154 passed in3.31s; existing TestClient deprecation kept.
  Log:/tmp/t215-api-unit-final.log. First restricted run stalled at TestClient and
  was terminated before rerunning with required loopback permissions. Full backend
  DB/MC suites not repeated: backend/core production code unchanged; new E2E uses
  actual PostgreSQL and runtime ownership/CSRF enforcement.
- A test round was invalidated by concurrent builds sharing .next; reran sequentially.
  New real-browser checks exposed/fixed primary hover contrast and duplicate SVG
  semantics. No disabled check, relaxed tolerance, invented metric or skipped test.
- Temporary test processes/files disappeared during implementation; replaced the
  manual setup with the repeatable isolated runner. Successful reruns above are
  the final evidence. Preview is separate from E2E and never uses an existing DB.

### Status and continuation
T2.15 and T2.16 DONE locally. Next T2.17; T2.18 is also dependency-unblocked.
Product contracts/limits: docs/architecture/product-pages.md. No fabricated public
catalog data (seeding T2.21), quality/frequentist/simulation/tracking pages before
those tasks. Engine notices retain original English lang tags; authored UI is
EN/pt-BR. Preview opened at http://127.0.0.1:59475/pt-BR; supervisor PID80561
(/tmp/experimentlab-pages-preview.pid). Logs:/tmp/experimentlab-pages-preview.log.
The supervisor owns a disposable local DB/API/web; stop it with SIGTERM to clean
its own services, or run `make web-preview` for a fresh preview after restart.
No real data was seeded. Normal API configuration is required for durable work.
No new commit/push/deployment. Owner GitHub identity/no AI coauthor preserved.

## Previous handoff — Phase 2 / T2.13–T2.14 review and publication (2026-12-04)

Owner supplied Claude's unfinished documentation report and asked to verify the
implementation, open frontend, correct task statuses, then commit/push all pending
tasks. Dependencies T2.12 DONE. Read state/handoff/tasks/spec, ADR-0006, chart/design
specs, apps/web/AGENTS.md and relevant installed Next documentation. Implemented
files matched the report; T2.13/T2.14 status updates had not been completed.

### Review and corrections
- T2.13 tokens, typography/Geist, translated loading/empty/error/badges/glossary,
  token WCAG tests and component axe checks are present and passing.
- T2.14 pure ECharts option builders/host, confidence/forest intervals, prospective
  power, conversion rates and quality display, accessible tables, unit/axis rules
  and ten synthetic SVG snapshots are present and passing. No statistical engine
  formula/tolerance change was needed. Charts are not yet wired to product pages.
- Found unescaped HTML tooltip interpolation for API-provided variant/comparison
  labels and custom units. Added text escaping plus two regression cases. No
  SVG snapshot update or dependency change. Original196tests now198.
- Updated TASKS/state/changelog/roadmap/docs with completed T2.13/T2.14 and T2.15 next.

### Evidence
- `make web-check`: lint/Prettier/typegen/tsc and Vitest198tests/11files passed;
  initial combined build hit local Turbopack socket EPERM. No failed gate hidden.
- Authorized standalone `EXPERIMENTLAB_API_ORIGIN=http://127.0.0.1:18000 NEXT_TELEMETRY_DISABLED=1 pnpm --dir apps/web build`
  →exit0, production locale routes generated. Turbopack invalidated its prior
  failed cache automatically. Log:/tmp/experimentlab-pnpm-build.log.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable PG16 admin URL> make check`
  →exit0,602 non-MC(91.26s), API437(87.44s), coverage91.07%, fastMC9(22.45s);
  lint/strict mypy/import contracts/OpenAPI drift clean.
  Log:/tmp/experimentlab-publication-check.log.
- Playwright-core from existing local cache + real Chrome: language switch pt-BR
  →EN, light/dark themes, mobile sidebar, no horizontal overflow or JS errors.
  Browser axe WCAG2.0/2.1A/AA, including contrast, produced zero violations in
  light/dark for the current system-status page. Does not cover future pages.
  Script:/tmp/experimentlab-browser-review.cjs; screenshots:
  /tmp/experimentlab-frontend-{desktop,dark,mobile}.png.
- Opened user browser via xdg-open http://localhost:13000/pt-BR. Preview remains
  active, Next loopback13000 and APIloopback18000 (health/version only; no account
  configuration). Production rewrite points to18000 for this local build only.
  Existing ports3000/8000 belong to other projects and were left untouched.

### Publication scope
Last commit is T2.5 (f0ffa6d). User's instruction covers pending T2.6–T2.14;
all related local changes preserved for publication. Git identity Felipe Sembay,
34893464+felipesembay@users.noreply.github.com; authenticated GitHub felipesembay.
No AI coauthor trailers. No deployment or hosting provisioned. Disposable
experimentlab-review-postgres stopped/removed after verification; user preview kept available.
Next task T2.15; T2.16 is also unblocked. This review is ready for the owner-authorized
commit/push; the immutable commit ID is available in Git history and the final report.

## Previous handoff — Phase 2 / T2.12 (2026-12-04)

Owner asked to start T2.12 (T2.1–T2.11 were implemented with Codex). Dependency
T2.1 DONE. Read AGENTS/state/handoff/task, spec NFR-07/08, overview, ADR-0001/0002/
0008, authentication.md and the Next.js 16.5 docs bundled in node_modules (APIs
differ from older Next: `proxy.ts`, `next/root-params`, Cache Components).

### Delivered
- `apps/web` (pnpm, Node 22): Next.js 16.5 App Router + Turbopack, `cacheComponents`,
  TS strict, Tailwind 4, shadcn/ui 4 (Radix, nova preset), next-intl 4.16, next-themes,
  TanStack Query 5, openapi-typescript 7, Vitest 5 + Testing Library. Lockfile committed
  locally (`apps/web/pnpm-lock.yaml`); `allowBuilds: false` for next-intl's optional
  native build scripts (prebuilt binaries used).
- Routing/i18n: `[locale]` root param (en, pt-BR) prerendered; `src/proxy.ts` locale
  negotiation; localized not-found; typed messages (en is source); locale switcher
  keeps path.
- Shell: collapsible sidebar (sheet on mobile), breadcrumbs from a data-driven nav
  model listing only implemented routes, language/theme menus, skip link, single
  `<main>`, labelled navs. Vendored shadcn edits (marked `ExperimentLab`): required
  localized labels, `SidebarInset` as `<div>` (vendor `<main>` nested landmarks — found
  by test), `useIsMobile` via `useSyncExternalStore` (lint). `cn` = clsx+tailwind-merge
  (dropped shadcn's extra `cn` package).
- API: same-origin `/api/v1` rewrite to `EXPERIMENTLAB_API_ORIGIN` (validated; **fixed at
  build time**); `scripts/export_openapi.py` → `apps/web/openapi.json` → `schema.d.ts`;
  typed `apiGet`; `ApiError` kinds problem/network/unavailable/invalid_response
  (`unavailable` added after smoke showed a stopped API surfaced as Next 500); retry
  policy network/5xx only.
- Single route: System status (real health + versions; states liveness ≠ DB/worker
  readiness). No other pages (ADR-0001).
- NFR-08 lint: `react/jsx-no-literals` + `no-restricted-syntax` on accessible-text
  attributes; probe file confirmed 4 violation kinds reported.
- Tooling: Makefile `web-install`, `web-check`, `web-api-types`, `web-dev`,
  `openapi-check` (added to `make check`); CI `web` job (install frozen, types drift,
  lint, format, typecheck, Vitest, build) + OpenAPI drift step in engine job;
  `.env.example` `EXPERIMENTLAB_API_ORIGIN`. Docs: docs/architecture/web.md,
  apps/web/README.md, overview link.

### Verification evidence
- `make web-check` → ESLint 0 warnings, Prettier clean, typegen+tsc clean, Vitest
  6 files/32 tests passed, `next build` OK (static /en, /pt-BR).
- `uv run ruff check .`, `ruff format --check` (186 files), `mypy` (92 files) and on
  the new script, `lint-imports` (3 kept), `make openapi-check` (up to date),
  `uv run pytest apps/api/tests -q` → 154 passed. DB/PG and MC suites not rerun:
  no API, engine or migration code changed.
- Real smoke: uvicorn API on loopback :18000 + `next start` :13000. `/` → 307 `/en`;
  pt `Accept-Language` → `/pt-BR`; rewritten health/version JSON with API request ID;
  `/en/nope` and `/pt-BR/...` localized 404; headless Chrome screenshots desktop/mobile,
  light/dark, API up and stopped. Both servers stopped. An unrelated process was
  listening on :8000 (not touched) — it exposed the build-time rewrite behaviour.

### Open points / next
- Next: T2.13 design system (WCAG AA contrast + axe; current palette/typography are
  shadcn neutral defaults, favicon is Next's default). T2.14 is also unblocked.
- Mutations (CSRF token fetch, Origin) not implemented in the client yet: add with the
  first writing page (T2.15/T2.16).
- Before T2.19/T2.20: behind the rewrite, the API's peer is the Next server, so per-IP
  auth limits would be shared; configure trusted-proxy forwarding narrowly or route
  `/api` at the edge. Web origin must stay in `CORS_ALLOWED_ORIGINS`.
- No commit, push or deployment performed.

## Previous handoff — Phase 2 / T2.11 (2026-12-04)

Owner explicitly authorized continuation after T2.10 if tokens/context permit.
No exact token counter is exposed; reported that limitation and continued with
available context. Read T2.11/FR-TRK/FR-EXP, validation/interpretation rules,
ADR-0005/0009 and existing frozen-input contracts. Dependency T2.9 is DONE.

### Delivered
- Owner-scoped newest-first run metadata history, limit/offset and validated
  experiment/status/type filters. Foreign experiment filter is 404.
- Side-by-side 2…10 distinct authorized run views with differing snapshot keys,
  same-input flag and exact statistical output equality for completed matching
  inputs. Removes only run IDs (including nested provenance) and computed_at;
  no rounding, pooling, method selection or new inference.
- POST rerun accepts no overrides, only successful source runs; atomically
  creates a fresh durable job/run plus source-link audit. Recomputes validated
  inputs/build and requires exact frozen params equality before enqueue.
  Build/plan/mapping/data/classification drift gives 409; actual dataset bytes
  are verified by the existing worker. Same queue/owner limits and CSRF guards.
- GET attachment exports JSON/full contract+snapshots, CSV/comparison summary,
  Markdown/quality+interpretations+reproducibility. Synthetic and exploratory
  labels retained; raw/adjusted p-values separated; no recommendation inferred.
- Text formula/control-prefix protection for spreadsheet cells, Markdown escaping,
  UUID-only filenames, nosniff/no-store. Numeric signs remain numeric. Single-run
  exports bounded to 1 MiB (413 above); larger/bulk async artifact flow is not added.
- No dependency, schema revision, engine formula/reference/template/tolerance
  changes. Docs/contracts: docs/architecture/run-history.md.

### Verification evidence
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable PG16 admin URL> uv run pytest apps/api/tests/test_result_exports.py apps/api/tests_db/test_run_history.py -x -q`
  →12 passed in 16.87 s: real z/bootstrap/permutation exact replay, queued/different
  inputs, scope/CSRF/limits/build drift, attachment contract/security, generated
  formula text, oversized formats, quality-only summary and numeric equality.
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable PG16 admin URL> make check`
  →all gates passed; log /tmp/experimentlab-t211-check.log. Ruff/format182files,
  strict mypy92files and 3 import contracts clean; 602 non-MC passed (87.07s,
  core99%); API/PG437 passed (84.86s), coverage91.07%; fastMC9 passed (20.29s).
  Final diff whitespace check clean. Existing Starlette deprecation remains visible.
- T2.11 DONE. No skip, new dependency, numerical formula or tolerance changes.
  Temporary no-volume PG16 experimentlab-t210-postgres stopped/removed after
  verification. No publication or commit performed; owner GitHub identity retained.

### Next task
T2.12 web scaffold, dependency T2.1 DONE. No frontend directories/pages created
before its implementation. Hosting/deployment and remote pushes still require
owner authorization. Current local deliverables complete T2.10 and T2.11.

## Previous handoff — Phase 2 / T2.10 (2026-12-04)

Owner requested T2.10 and authorized continuation if context permits. Dependency
T2.3 is DONE. Read state/handoff/task, plan/result contracts, business rules and
statistical interpretation/validation specs. Existing T2.6–T2.9 work preserved.
No commit, remote push, deployment, dependency or numerical tolerance changes.

### Delivered and acceptance evidence
- Session-scoped experiment CRUD, archive/unarchive, version listing/detail,
  current draft editing, monotone concurrent version creation with reason,
  optimistic SHA-256 lock, idempotent locking, JSON-pointer diff and audit APIs.
- Same canonical hash as analysis snapshots. Referenced drafts cannot be edited
  or retroactively locked. Locked updates also blocked by existing database trigger.
- Owner locks serialize lifecycle writes with enqueue. Mutations/audit atomic;
  foreign nested IDs indistinguishable from missing; POST/PATCH actual 16-KiB cap.
- Documented deterministic mvp-1.0 policy, defined before testing. Decisions
  include frozen run/input identity, recommendation, numeric evidence and rationale.
  Client cannot override computed recommendation. Invalid/non-confirmatory,
  unsupported estimands and superseded plans cannot authorize ship.
- Primary additive CI must clear planned MDE and declared-family rejection;
  every guardrail must clear its absolute tolerance. Non-significance is not
  safety/no effect. Two-arm z/Welch/Student support; other estimands remain
  inconclusive. Pointwise clearance is not formal joint non-inferiority.
- Alembic 0006 policy/evidence defaults preserve legacy records; strengthened SQL
  ship guard validates confirmation, latest hashed lock, primary MDE and guardrails.
  Reversible migration/metadata parity verified. Archived experiments reject enqueue;
  experiments with runs must be archived rather than deleted.
- Contracts/limits: docs/architecture/experiments.md and
  docs/statistics/decision-rules.md. English code/docs; no frontend created.

### Tests
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache TEST_DATABASE_URL=<disposable local PG16 admin URL> uv run pytest apps/api/tests/test_decision_policy.py apps/api/tests_db/test_experiment_http.py apps/api/tests_db/test_migrations.py -x -q`
  →55 passed in 7.92 s. Includes actual HTTP/upload/lock/worker/decision execution,
  isolation, concurrent versions, guarded decisions and migration round-trip.
- Same environment, `make check` →all gates passed (log
  /tmp/experimentlab-t210-check.log): ruff/mypy (90 files)/import contracts clean;
  588 non-MC passed, core 99%; API/PG 425 passed, coverage 90.56%; fast MC 9 passed.
  Two extra integration cases were added after the first collection and included
  in the API425 pass: referenced-draft immutability/audit rejection and direct SQL
  primary/guardrail/policy guard probes. Final ruff/format check (177 files) passed.
- Initial failing audit test exposed JSON null vs SQL NULL; omitted absent before
  snapshots and reran successfully. No hidden skip or tolerance relaxation.
- Known upstream Starlette TestClient deprecation remains visible.

### Continuation
T2.10 DONE. Next T2.11 (dependency T2.9 DONE): history/compare/rerun/export.
No exact token accounting tool is exposed; do not report invented consumption.
Temporary no-volume PG16 container experimentlab-t210-postgres remains running
on loopback 32772 for the authorized continuation; stop when verification ends.
No new remote publication authorized. GitHub owner identity/no AI coauthor retained.

## Previous handoff — Phase 2 / T2.9 (2026-12-04)

Owner requested T2.9. Read state/handoff/tasks/spec, architecture/jobs/storage/auth,
plan/result/mapping contracts, quality/frequentist/interpretation/validation specs
and ADR-0005/0009. Dependencies T2.4/T2.7 are DONE. Existing T2.6–T2.8 local work
preserved; no new commit/push/deployment authorization inferred.

### Delivered
- Authenticated owner-scoped POST /api/v1/experiments/{identifier}/runs → 202 and
  GET /api/v1/runs/{identifier}; typed parameters/analyses/classification/results,
  actual streamed16-KiB JSON cap and eight pending jobs per owner under actor lock.
  Shared JSON-budget adapter preserves T2.8's existing cap/protections.
- Validated plan/mapping/request snapshots, canonical input/plan/mapping/data hashes,
  actual source/lock fingerprints, explicit supplied build commit, installed engine/
  dependency/Python/platform metadata and seed. No fake unknown commit/lock digest.
  Build/lock configuration required for enqueue; worker revalidates before data I/O.
- Database-generated run IDs retained. Analysis job payload has only fixed schema
  version; worker resolves the linked run through claim owner/job ID. No payload
  owner/path/import capability. CLI registry now includes analysis.run and ping.
- Quality-first spawned handler calls the existing nine explicit frequentist
  methods, records QualityReport/AnalysisResult, unavailable-estimate codes, missing
  outcome exclusions, declared correction families and deterministic interpretations.
  No automatic test choice, data cleaning, inferred allocation or observed power.
- Scalar binary tests/pairwise means/rank/logistic/resampling, omnibus 2×k chi-square,
  seeded bootstrap/permutation and separate primary/secondary/guardrail families.
  Raw p-values remain raw; adjusted values drive declared family decisions;
  intervals remain pointwise without simultaneous practical claims.
- Engine interpreter extended with validated optional family/index context in
  EN/pt-BR. Raw-tail probability wording remains tied to raw p, adjusted rejection
  is separate. Numerical tests/correction formulas/seeds/tolerances are unchanged.
- Conservative confirmation derives from hashed lock/method/metric/parameter match,
  valid quality and supported inference/design; explicit reason codes for draft,
  observation, critical/warning/insufficient data, non-estimable or unsupported cases.
  No exploratory/observational/limited run authorizes a rollout recommendation.
- Supervisor's live fenced transaction validates complete result/identity/method/
  quality/family/confirmation context, writes job/run/report/audit atomically.
  Shared permanent error classes work consistently across CLI/spawn identities.
- Alembic 0005 confirmation CHECK + unsafe-ship trigger. Invalid/non-confirmatory
  runs cannot be marked confirmatory/ship via a later service or raw runtime SQL.
  Unsafe legacy true flags reset on upgrade; complete decision matrix remains T2.10.
- Operation/contracts/limits and remaining scope: docs/architecture/analysis-runs.md.
  API/architecture/jobs/DB docs, statistical reporting docs, ADR-0009, .env.example,
  roadmap/state/tasks/changelog updated. No dependency or lock resolution changes.

### Verification evidence
- Initial computation suite: `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests/test_analysis_compute.py -x -q`
  →21 passed (1.68 s), checking all nine engine methods, critical quality,
  multiplicity, observational/draft states and seeded numerical reproducibility.
- Real-session/spawned-worker/migration suite:
  `TEST_DATABASE_URL=<disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests_db/test_analysis_jobs.py apps/api/tests_db/test_migrations.py -x -q`
  →34 passed (12.57 s) before adding extra boundary cases.
- Extended targeted computation/integration suite in the same environment:
  `uv run pytest apps/api/tests/test_analysis_compute.py apps/api/tests_db/test_analysis_jobs.py -x -q`
  →38 passed (15.15 s), including CLI handler registration, atomic audit rollback,
  stale-attempt report fencing, snapshots, owner isolation, build mismatch,
  bounded body/capacity and populated 0004→0005 downgrade/re-upgrade safety.
- Reporting correction verification:
  `uv run pytest packages/core/tests/unit/test_interpretation.py apps/api/tests/test_analysis_compute.py -x -q`
  →42 passed (1.84 s), including 7 new EN/pt-BR raw-significant/adjusted-nonsignificant
  and inconsistent-context cases. No numerical test/tolerance weakened.
- Final complete gate:
  `TEST_DATABASE_URL=<same disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  →ruff lint/format clean (166 files), strict mypy clean (85 source files),
  3 import contracts kept; 559 tests passed (18 MC deselected, core coverage
  rounded 99 %); API/DB 394 passed, 90.58 % coverage (required 80 %);
  fast MC 9 passed (20.00 s). Final log /tmp/experimentlab-t29-final-check.log.
- 45 new tests total: 21 computation, 17 real integration/migration, 7 reporting.
  Scientific comparisons use existing rtol 1e-10/atol 1e-12; seeded quantities repeat.
  No tests skipped, seeds changed or gates/tolerances relaxed. Existing upstream
  Starlette HTTPX TestClient deprecation warning remains visible.
- Full regression initially found two old repository tests failing because allowing
  explicit run IDs made copy-based creation reuse an identity. Restored the original
  field allowlist/database identity policy and resolved runs through job association.
  Subsequent gate passed. An independent-fixture import and missing test imports
  were fixed; failures were not suppressed or tests removed.
- Review found adjusted p-values temporarily receiving raw-tail narration. Corrected
  reporting in the engine with typed validated family context and focused locale
  tests, preserving raw numeric results. This is the only core implementation change;
  stats/power/quality numerical code is unchanged.
- PostgreSQL16 disposable container experimentlab-t29-postgres, loopback32771,
  no volumes/real data, stopped/auto-removed after final verification. Generated
  test databases were dropped; no configured database was migrated/cleared.
- git diff --check clean. No commit, push, cloud resource or deployment.

### Next task / operational boundaries
- Next T2.10: experiment/plan creation, versions/lock/hash/diff/audit/decisions.
  Reuse canonical digest of validated ExperimentPlan.model_dump(mode=json).
  Full BR-01 guardrail/practical decision matrix is not provided by T2.9's minimum
  DB safety trigger. No decision or plan-creation HTTP endpoint was added early.
- API/worker must share immutable code/dependencies, commit setting and exact lock
  artifact; source/manifest mismatch rejects rather than fabricating reproducibility.
  Build source fingerprints do not prove humans had not inspected outcomes.
- Bounds: 16 metrics, 8 arms, 1M rows/128 columns/10M cells/128 MiB decoded, bounded
  covariate cardinality/logistic design/resampling work,300s worker deadline,
  three attempts and existing 1-MiB output cap. Succeeded workflow can contain
  unavailable estimates: consumers must inspect quality/errors/reasons.
- Native allocations/host deadlines/disk/latency remain deployment checks; no
  performance benchmark claimed. NFR-06 deletion/retention/shared-object GC and
  public demo seeding remain explicit later work. Preserve GitHub owner identity
  and no-AI-coauthor preference on any later explicitly requested publication.

## Previous handoff — Phase 2 / T2.8 (2026-12-04)

Owner requested T2.8. Read continuity/task/spec, architecture, existing engine power
contracts/functions/tests, statistical power/conventions/interpretation/validation
specs and accepted ADR-0003/0009. Dependency T2.1 is DONE. Existing T2.6/T2.7 local
changes preserved; no new publication authorization inferred.

### Delivered and acceptance decisions
- Five typed synchronous POST endpoints under /api/v1/power: two-proportions,
  two-means (solve n/power/MDE), multi-arm, duration and curve. HTTP adapters call
  the application service; numerical calculations remain in experimentlab.power.
- Sample-size result is the unchanged PowerResult, wrapped with prospective purpose,
  solve_for, declared effect direction and installed engine version. Fixed-design
  estimates use a structured contract supporting saturated power 0/1, explicit
  modeled fractional treatment counts, assumptions/warnings and formula reference.
- Absolute/relative effects, directions, greater/less/two-sided alternatives,
  unequal allocation and historical SDs; Welch default, explicit equal-SD Student.
  Relative means require a positive historical baseline. Reject ambiguous unknowns,
  contradictory one-sided directions and retrospective/result-data fields.
- Multi-arm Bonferroni/Holm first-step sizing, explicit allocation or sqrt(m)
  heuristic with warning; optional existing DEFF/cluster inflation for sizing only.
  No cluster fixed-n inverse approximation invented; unsupported combinations give 422.
- Duration/full-week results and four curve families for both metric types where
  applicable. Curves compose scalar engine calls, retain all design options and
  per-point warnings, preserve order/duplicates and reject invalid points atomically.
- Exact five POST paths may use pre-auth sessions for anonymous demo computation;
  existing Origin/CSRF/IP/user limits still run. No broader method/path exemption,
  business persistence, workspace write or job execution. Persistent security rows
  are the only DB changes; signed-in users also work with their current CSRF.
- Actual streamed JSON body cap 16 KiB, bounded design ranges/treatments and max 50
  curve points. Unreachable/out-of-range computations give generic RFC9457 422;
  no request/engine exception values leaked. API support limits do not alter core
  acceptance tolerances or imply a hard OS CPU/latency guarantee.
- Contracts/settings/limits/approximations in docs/architecture/power-api.md;
  auth/API/architecture/statistical power docs, roadmap/changelog/continuity updated.
  No dependencies, lockfile resolution, migration or core source changes this task.

### Verification evidence
- Initial targeted numerical/security HTTP suite:
  `TEST_DATABASE_URL=<disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests_db/test_power_http.py -x -q`
  → 66 passed (14.94 s); subsequent boundary/security cases bring T2.8 total to 74.
- `TEST_DATABASE_URL=<same disposable local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → ruff lint/format clean (152 files), strict mypy clean (75 source files),
  3 import contracts kept; 514 tests passed (18 MC deselected, core coverage
  rounded 99 %), API/DB 356 passed (92.66 %), fast MC 9 passed (21.91 s).
- After adding explicit direction to the response envelope and refining fixed-design
  assumption text, final consolidation in the same environment:
  `make lint typecheck imports test-api` → clean; 356 API/DB tests passed (44.16 s),
  coverage 92.66 % (required 80 %). No numerical code/seed/tolerance changed; core
  source is unchanged, so no additional statistical MC run was required.
- All 74 new cases use real PostgreSQL/runtime-role pre-auth/auth sessions and
  synthetic design assumptions. Exact sample/duration contract comparisons and
  floating rtol 1e-10/atol 1e-12 comparisons against direct engine calls cover both
  directions, relative/absolute inputs, variance models, unequal allocation, all
  unknowns, multi-arm/cluster correction, all curve families and duration.
- Security/boundaries: saturated power, regime warnings, invalid/unreachable inputs,
  strict numeric/enum/schema rules, 50-point/16-KiB caps, contradiction/extra-field
  rejection, visitor and signed-in access, POST-only allowlist, unchanged business
  tables, Origin/CSRF enforcement, rate rejection before engine execution, OpenAPI
  and input/log privacy. No tests skipped or coverage/statistical gates relaxed.
- Early test setup used an unsupported generic one-sided enum name; corrected to
  the engine's greater/less contract and added contradictory-direction rejection.
  One pytest parameter collided with reserved request; renamed only that parameter.
  Style failures were fixed without exemptions. Existing Starlette HTTPX TestClient
  deprecation warning remains visible and does not fail the gate.
- PostgreSQL16 container experimentlab-t28-postgres, loopback32770, no volumes/real
  data, stopped/auto-removed after verification. Test databases are generated UUIDs
  and dropped by fixtures; the configured database was not migrated or cleared.
- git diff --check clean; no changes in packages/core. No commit/push/deployment.

### Next task and limits
- Next: T2.9 quality/frequentist run orchestration via durable jobs, provenance,
  confirmatory labeling and FR-DQ-03/BR-01/02. Dependencies T2.4/T2.7 are DONE.
  Re-read statistical specs/quality contracts; existing CLI registers only ping.
- Power inputs are prospective historical assumptions. No p-values/observed outcomes,
  automatic method selection, locked plans or statistical conclusions are created.
  Fractional fixed-design modeled counts, approximation/regime limitations and
  synchronous API bounds are documented; deployed latency/host budgets remain
  T2.19/T2.20 verification, not an invented benchmark.
- Existing NFR-06 object/account deletion/retention and shared-object GC remain M2
  lifecycle work; no unrelated lifecycle/public dataset seeding added here.
- No new dependencies/cloud resources/real data. Preserve owner GitHub identity and
  no-AI-coauthor preference on any later explicitly requested publication.

## Previous handoff — Phase 2 / T2.7 (2026-12-04)

Owner requested the next task T2.7. Read PROJECT_STATE/HANDOFF/TASKS, PROJECT_SPEC,
architecture, ADR-0001/0004, statistics/data-quality and the T2.5/T2.6 contracts.
Dependencies T2.5/T2.6 are DONE. Existing uncommitted T2.6 work was preserved.

### Delivered and acceptance decisions
- Dataset service plus HTTP adapters for authenticated multipart CSV/Parquet uploads,
  authorized dataset catalog/detail, bounded previews and column mapping PUT/GET.
  Multipart request and typed response contracts are represented in OpenAPI.
- Private streamed request staging happens after auth, before multipart parsing;
  actual bytes are capped independently of Content-Length. One file, bounded form
  fields/JSON, file/row/column/cell/string/decoded limits and one concurrent upload
  by default per app instance; busy slots return429/Retry-After1 and always release.
- Strict UTF-8/BOM CSV with conservative scalar inference and shared snake-case
  normalization; reject ambiguous names/ragged rows. Parquet magic/metadata/flat
  types/Thrift bounds, small-batch full validation and decoded expansion limits.
  Clean schema metadata and zstd output; existing storage supplies SHA-256 identity.
- Synthetic classification derives synthetic source/namespace/provenance. No row
  cleaning, duplicate removal, statistical method, automated method choice or
  quality conclusion. Mapping checks column references/role consistency only.
- Dataset/version/audit metadata are one transaction, and mapping/audit another.
  Mapping changes append immutable IDs, including identical PUT retries, protecting
  future run provenance. Public mapping mutation remains denied; T2.21 seeds
  trusted public mappings. No arbitrary owner IDs/storage paths are accepted.
- JSON preview is display-only: formula-looking strings are apostrophe-prefixed,
  long strings truncated, nonfinite values null, and large integers strings to
  avoid JavaScript precision loss. Stored analysis values remain unescaped.
  No CSV export introduced; T2.11 must apply a tested spreadsheet export policy.
- Operation/limits/security/acceptance contract: docs/architecture/uploads.md.
  .env.example, API README, storage/architecture, roadmap/changelog and continuity
  documents updated. No new migration or core source changes.

### Dependency and verification evidence
- Added python-multipart>=0.0.34,<1 to API base dependencies: required for bounded
  multipart parsing (not a heavy analytical library). uv sync succeeded with
  approved network after sandbox DNS failure. Tested/locked 0.0.34; refreshed
  tested floor via uv lock --offline. No existing locked package versions changed.
  Earlier T2.6 dependency additions remain intact.
- Targeted conversion + HTTP suite before final contract/display cases:
  `TEST_DATABASE_URL=<disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv run pytest apps/api/tests/test_dataset_conversion.py apps/api/tests_db/test_datasets.py -x -q`
  → 73 passed (the HTTP file was initially named test_datasets.py, then renamed).
- Final gate:
  `TEST_DATABASE_URL=<disposable local PG16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → ruff lint/format clean (145 files), strict mypy clean (70 source files),
  3 import contracts kept; 440 unit/reference/API/PostgreSQL tests passed
  (18 MC deselected; core coverage rounded 99 %); API/DB 282 passed,
  coverage 91.75 % (required 80 %); fast MC 9 passed (20.12 s).
- T2.7 adds 76 tests (51 conversion/property/display and25 HTTP/integration).
  Hypothesis exercises Unicode/quoting round trips and binary CSV/corrupt-Parquet
  inputs. Structural/decoded/compressed-expansion bounds, actual streamed sizes,
  formula storage vs display, checksum round trips, public/private scopes,
  unknown/duplicate mapping fields, immutable IDs, audit atomicity, storage/DB
  failures, slot concurrency/release, duplicate-content tenant isolation and
  OpenAPI typed/binary schemas are tested with synthetic data and runtime grants.
- Initial whole-suite collection found the new test_datasets module colliding
  with core's existing module. Renamed only the new file to test_dataset_http.py;
  whole suite passed. No assertion, statistical tolerance or coverage gate relaxed.
- Existing Starlette HTTPX TestClient deprecation warning remains visible.
  No tests skipped. git diff --check clean; packages/core unchanged.
- Disposable PostgreSQL16 container experimentlab-t27-postgres, loopback32769,
  no volumes/real data, stopped and auto-removed after verification. Test fixtures
  created/dropped UUID-named databases; no configured database was migrated/cleared.

### Limits and next task
- Object publication and PostgreSQL are not one distributed transaction. Audit/DB
  failure can leave a shared unreferenced digest; never blindly delete it. NFR-06
  reference counting/GC/deletion/retention remains explicit M2 lifecycle work.
- App decoded budgets are not hard OS memory/CPU isolation: Arrow allocates a
  batch before checking its size; Python overhead is additional. Deployment must
  size process count/memory, bound HTTP duration and monitor temporary disk.
- Profiling/quality/analysis handlers and async orchestration remain T2.9;
  curated public seeding remains T2.21. No frontend or empty profiling endpoint.
- Next: T2.8 power endpoints, per TASKS.md and existing engine contracts/specs.
  T2.6 global unsafe-method policy currently requires signed-in users; any public
  pure-computation policy should be explicit and preserve CSRF/rate/demo protections.
- No real data upload, cloud calls, commit, push or deployment. Preserve owner's
  GitHub author/no-AI-coauthor preference if publication is requested later.

## Previous handoff — Phase 2 / T2.6 (2026-12-04)

Owner resumed T2.6 after the explicit pause. Read state/handoff, task/spec,
ADR-0008 and relevant API/repository/database/storage/security documentation.
Dependencies T2.3 and accepted ADR-0008 are DONE. No new publication authorized.

### Delivered and acceptance decisions
- Backend-owned Argon2id registration/login, generic duplicate/credential responses,
  validated emails/passwords/locales, bounded JSON bodies and successful-login rehash.
- Alembic 0004: digest-only opaque sessions, user-delete cascade, absolute/idle
  expiration and shared HMAC-keyed fixed-window rate counters; explicit runtime grants.
- Secure/HttpOnly/SameSite=Lax host-only cookies, pre-auth CSRF bootstrap, login
  rotation, logout/all-device revocation, capped sessions and expired-record cleanup.
- Global API guard: trusted session-derived Actor, exact Origin plus session-bound
  HMAC CSRF on unsafe methods, IP/user/identity rate limits and fail-closed errors.
  Health/version/docs stay independent of auth configuration/database readiness.
- Read-only demo metadata with optional operator-selected dedicated curated owner;
  repository write predicates and queue enqueue deny read-only actors even with UUIDs.
- Reusable current_actor/require_user/demo_actor dependencies; no upload/statistical
  business routes, frontend pages, core algorithm changes or real user records.
- Configuration/local operation/HTTP flow/security checklist in
  docs/architecture/authentication.md, ADR/architecture/API README and .env.example.
  Continuity, task status, project README/roadmap and changelog updated.

### Dependencies
- API adds argon2-cffi >=25.1,<26 (password hashing) and email-validator >=2.2,<3
  (Pydantic EmailStr syntax validation; no deliverability lookup). Installed with
  approved network access. New lock packages: argon2-cffi25.1.0,
  argon2-cffi-bindings26.2.0, email-validator2.4.0, dnspython2.9.2. Comparison with
  HEAD lock confirms no existing resolved package versions changed.
- Strong production Argon2 defaults are used in tests, never reduced to pass a gate.
  An older time-cost policy is generated only for the explicit rehash regression.
- import-linter also forbids auth libraries in core; 3 contracts remain enforced.

### Verification evidence
- `TEST_DATABASE_URL=<disposable local PostgreSQL 16 admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → lint/format clean (138 files), strict mypy clean (65 source files), 3 import
  contracts kept; 362 tests passed (18 MC deselected, core coverage rounded 99 %),
  API/DB 204 passed (89.61 % coverage), fast MC 9 passed (21.19 s). This included
  33 new security/migration tests with all production changes in place.
- Added two final regression cases for the default environment-driven service
  factory, restricted runtime role, engine disposal and rejection of insecure
  cookies when app environment overrides local process configuration.
  `uv run pytest apps/api/tests_db/test_auth.py -q` with the same test environment
  → 35 passed (7.14 s).
- Final consolidated gate with those two tests:
  `TEST_DATABASE_URL=<same disposable local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make lint typecheck imports cov test-api`
  → lint/format/types/import contracts clean; 364 tests passed (18 MC deselected,
  core coverage rounded 99 %); API/DB 206 passed, 89.98 % coverage (threshold80 %).
  Auth HTTP module rounded 99 %, service97 %; no tests skipped or thresholds relaxed.
  Fast MC was already green with the same production/core code and was not repeated.
- Existing Starlette warning about deprecated HTTPX TestClient support remains
  visible; tests pass with the locked versions. No scientific tolerances changed.
- PostgreSQL16 container experimentlab-t26-postgres, loopback32768, no volumes,
  stopped/auto-removed after verification. Generated test databases were dropped.
- `git diff --check` clean; no changes under packages/core. No commit/push/deploy.

### Findings, operation and next task
- Initial joint run found auth fixtures leaking committed synthetic rows into the
  migration fixture database. Fixed by a separate UUID-named auth database; the
  full suite then passed. No test assertion/coverage threshold was weakened.
- Review ensured session eviction always retains the newly issued cookie when
  last-seen timestamps tie; bounded cleanup remains internal to trusted auth SQL.
- Cookies require same-site frontend/API routing (same origin or API subdomain).
  Unrelated host domains need routing or an explicitly implemented bearer/refresh
  alternative at T2.20. TLS/proxy allowlists/provider limits remain deployment checks.
- Email verification, reset delivery and OAuth are deferred under ADR-0008; no
  administrative reset endpoint is claimed. NFR-06 data deletion/retention and
  object GC/lifecycle still require services before those operations/M2 acceptance.
- T2.21 will seed curated demo data; T2.6 does not seed a real account/dataset.
- Next: T2.7 upload validation, Parquet conversion and mapping endpoints, using
  require_user, actor-scoped repositories and T2.5 storage. Do not accept owner IDs.
- No raw data/real credentials, commit, remote push, deployment or cloud resources.
  Preserve owner's GitHub identity/no-AI-coauthor preference on future publication.

## Previous owner-requested pause (2026-12-04; resumed)

The owner paused before T2.6 implementation after a read-only requirements review.
The later explicit request to resume authorized the implementation recorded above.

## Previous handoff — Phase 2 / T2.5 (2026-12-04)

Owner requested T2.5; dependency T2.1 is DONE. Re-read continuity, TASKS,
PROJECT_SPEC storage/data requirements, architecture, ADR-0004 and existing
silver/checksum code. Preserved all pending T2.4 code/docs; no commits/pushes.

### Delivered
- `experimentlab_api.storage`: ObjectStorage protocol, frozen ParquetRef and
  StoredObject metadata; explicit Classification with synthetic namespace/metadata.
  Exact-byte SHA-256 identity; no caller-provided paths/keys/URLs are accepted.
- Local adapter stages privately, validates bounded Parquet metadata, fsyncs and
  publishes via exclusive hard link. Duplicate writes verify existing bytes;
  corruption is not overwritten. Rejects symlinks/FIFO/nonregular objects.
- S3 adapter uses conditional IfNoneMatch PutObject, Content-MD5 transport checksum,
  classification/SHA metadata, bounded conflict/delete-race retries. No public ACL,
  bucket creation, presigned URL or delete/GC API. ETag is not used as a digest.
- Both read paths expose only seekable verified snapshots, with bounded streaming
  and cleanup. Oversized/truncated/corrupt data and permission/network failures
  stay explicit; no implicit local fallback. Metadata validation is not full data
  page scanning or statistical/data-quality validation (T2.7/T2.9).
- Storage settings/factory select local by default and lazily import the S3 SDK;
  incomplete explicit S3 config fails. Credential settings are secret; no data is
  logged. Authorization is by repositories before obtaining a storage reference.
- Docs/ADR/README/.env configuration and task/state/changelog/roadmap updated.
  No new HTTP endpoints, core algorithms or schema migrations.

### Dependencies and verified compatibility
- Optional API extra `experimentlab-api[s3]`: boto3 >= 1.44.18, < 2 (tested SDK
  feature floor). Dev selects this extra for SDK/Stubber contracts. Local runtime
  works without it; imports of boto3/botocore are forbidden in core via import-linter.
- SDK dependency python-dateutil < 3 required replacing workspace 4.0.0 with
  2.9.0.post0. Its tzdata dependency is replaced by six. New lock entries: boto3
  1.44.18, botocore 1.44.18, jmespath 1.1.0, s3transfer 0.19.3, six 1.17.0.
  Lock comparison confirms no other existing resolved versions changed; scientific
  package versions/core source unchanged. No unsupported override used; regressions
  below ran with the resolved SDK-compatible environment.

### Verification evidence
- `UV_CACHE_DIR=/tmp/experimentlab-uv-cache uv sync`: dependencies installed after
  approved network access; no AWS account/real credentials used. Narrowed SDK floor
  to tested 1.44.18 and refreshed lock with `uv lock --offline` (same resolved versions).
- `TEST_DATABASE_URL=<disposable local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → ruff lint/format clean (131 files), mypy strict clean (61 source files), 3 import
  contracts kept; 329 unit/reference/API/PostgreSQL tests passed (18 MC deselected,
  core coverage rounded 99 %); API/DB 171 passed, 87.59 % coverage; fast MC 9 passed
  (338 deselected, 21.34 s). No thresholds/seeds/tolerances changed.
- Storage suite: 34 passed; after metadata-only SDK floor change, repeated
  `uv run --frozen pytest apps/api/tests/test_storage.py -q` → 34 passed in 0.78 s.
- Unit/contracts cover byte-identical round trips, concurrent local publication,
  checksum failures, invalid/oversized streams, path/FIFO guards, snapshot stability,
  S3 409/412 races, body closure, truncation, permission/connection failures, config
  privacy and local operation with SDK imports blocked. Official Stubber uses
  explicit synthetic credentials; no S3 provider/network call was made.
- Disposable PostgreSQL 16 container experimentlab-t25-postgres (loopback port
  32771, no volumes) used only for existing regression tests; stopped/auto-removed.
- `git diff --check` clean. Core source unchanged, no new migration, raw dataset,
  real credential, bucket provisioning, commit, push or deployment.

### Next task and limits
T2.6: auth/session/CSRF/rate limit/demo workspace per ADR-0008. T2.7 will consume
this storage contract for validated conversion/uploads. Storage is a trusted
internal adapter: services must authorize via repositories first; a hash is not
an access capability. Orphan/refcount retention/account deletion needs lifecycle
services; no PostgreSQL/object-store distributed transaction is claimed.
S3 vendor interoperability, private bucket policy and provisioning remain T2.20
checks with owner authorization. Metadata-only Parquet validation and Linux local
filesystem assumptions are documented in docs/architecture/storage.md. Preserve
GitHub author/no-AI-coauthor preference; no new publication authorized here.

## Previous handoff — Phase 2 / T2.4 (2026-12-04)

Owner requested T2.4. T2.2/T2.3 prerequisites are DONE. Re-read continuity, TASKS,
PROJECT_SPEC, ADR-0005, architecture/schema and repository rules. Preserved the
existing T2.3 implementation and docs. No commits/pushes/deployment this turn.

### Delivered
- `jobs.queue`: JobQueue protocol and PostgreSQL adapter; actor-scoped enqueue,
  optional atomic job/run insertion, short caller-owned transactions, ready claims
  via SKIP LOCKED, owner lock + fresh count, READ COMMITTED enforcement and quota.
- Alembic 0003: UUID lease token/expiration, recovery index and state consistency
  constraint. Populated upgrades requeue prior manually running jobs/runs and
  clear stale results/confirmation. Schema metadata and head assertions updated.
- Fenced heartbeat/completion, hard deadline, bounded exponential retry, restart
  recovery, fixed safe failure codes. Result and job completion commit atomically.
  Standalone jobs persist status; results persist only for linked analysis runs.
- `python -m experimentlab_api.worker [--once]`, `make worker`, validated env
  settings, trusted handler registry, spawned calculations, bounded JSON IPC,
  SIGINT/SIGTERM cleanup, POSIX process groups, Linux parent-death SIGKILL with PID
  race check. Claim owner determines resource actor, never payload identity.
- Logs include only safe job UUID/attempt/failure codes; child output/exception
  messages are suppressed. Repository reads omit lease tokens. Generic job CRUD
  now updates run-after only; lifecycle execution fields belong to JobQueue.
- CLI registers only infrastructure `system.ping` (empty payload). No statistical
  handler, upload/auth route or orchestration implementation claimed before T2.9.
- Docs: jobs.md, database/repositories/overview, ADR-0005 implementation, READMEs,
  .env.example, task/state/roadmap/changelog. No dependencies or lockfile changes.

### Verification evidence
- Disposable `postgres:16`, container experimentlab-t24-postgres, random loopback
  port 32770, no host volumes. Queue fixtures use independently committed
  connections and SET ROLE experimentlab_app; all experiment metadata synthetic.
- Initial 25 migration tests passed. Focused queue suite ultimately 29 passed;
  expanded cases cover concurrent row/owner locks, quotas, future run-after,
  retry/deadline/lease limits, stale token/owner rejection, rollback, raw foreign
  references, CLI and process lifetime/shutdown, plus actual supervisor SIGKILL
  proving Linux kills its calculation before a new worker recovers the job.
- One initial focused run failed because structlog referenced a closed pytest
  capture sink between tests. Refreshing logging per fixture fixed test isolation;
  reruns passed. No test skipped or tolerance relaxed. Ruff findings corrected.
- `TEST_DATABASE_URL=<disposable local admin URL> UV_CACHE_DIR=/tmp/experimentlab-uv-cache make check`
  → ruff lint/format clean (123 files), strict mypy clean (55 source files), 3 import
  contracts kept; 295 tests passed (18 MC deselected, core coverage rounded 99 %);
  API/DB 137 passed in 11.24 s, coverage 84.89 % (unchanged required gate 80 %);
  fast MC 9 passed (304 deselected, 19.89 s).
- New tests: 29 queue/worker integration cases, 9 settings/policy cases, one legacy
  populated lease migration regression. Existing repository job-update test now
  checks run-after instead of bypassing queue execution state; still tests
  cross-user denial and own mutation. No numerical tests changed.
- Real spawned children and CLI execute code that parent-only coverage does not
  fully trace; recorded coverage is not inflated. No thresholds/config relaxed.
- `uv run --frozen alembic upgrade head --sql` and `downgrade head:base --sql`
  passed; SQL under /tmp only. Tests perform real online upgrade/downgrade and
  `alembic check` parity. Existing upstream Starlette HTTPX warning retained.
- PostgreSQL test container stopped/auto-removed. Core, lockfile and dependency
  manifests unchanged by T2.4. No raw dataset/secret added.

### Next task and limits
T2.5: local/S3-compatible content-addressed Parquet storage adapter. T2.6 auth
must provide trusted actors; T2.9 adds statistical handlers, full result validation
and analysis routes. Worker delivery is at least once: handlers must be
idempotent and avoid unfenced external commits. Queue recovery is a trusted global
background adapter, not HTTP/user CRUD. Parent-death protection is Linux-specific;
handlers cannot create unmanaged descendants; OS/container must reap orphans.
No new remote publication. Preserve GitHub identity/no-AI-coauthor preference.

## Previous handoff — Phase 2 / T2.3 (2026-12-04)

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

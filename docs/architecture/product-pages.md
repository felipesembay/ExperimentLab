# Product pages (T2.15 and T2.16)

Acceptance defined before implementation. Dependencies T2.7/T2.14 and T2.8/T2.10
are DONE. Existing public API and generated schemas are the source of truth.

- Overview provides session access, live workspace links and real experiment
  summaries; no invented experiment metrics. Anonymous/demo reads stay read-only.
- Catalog lists paginated public/own datasets, explicit classification/license,
  authenticated CSV/Parquet upload, and detail links. Explorer selects a dataset
  version, displays safe bounded previews and immutable mapping history. Users
  explicitly select roles, treatment labels, outcomes and optional covariates.
- Designer edits the complete ExperimentPlan contract, metrics and arms through
  labelled fields, saves drafts, reads history, appends reasoned versions, locks
  using the displayed expected hash, and displays server-computed diffs. Server
  concurrency/ownership/immutability errors preserve user input for review.
- Prospective power supports proportions/means, sizing/power/MDE, explicit
  direction/sidedness, allocation/multi-arm/cluster planning, API curves and
  duration. Historical assumptions, warnings and units accompany results. No
  observed power, inference, method selection or numerical solver in the browser.
- Session cookies and CSRF on every write, no credential persistence, no automatic
  write retry. Clear workspace caches across login/logout; never cache raw uploads.
- EN/pt-BR, keyboard labels, loading/empty/error states, responsive tables/forms,
  meaningful Vitest tests and real browser end-to-end checks. Engine tolerances
  remain unchanged. Do not mark tasks DONE until evidence is recorded in HANDOFF.

Only implemented pages enter navigation. System status moves to /status; / is the
Overview. Product workflows that belong to T2.17/T2.18 are not linked prematurely.

## Implemented routes and behavior

| Locale-less route | Behavior |
|---|---|
| `/` | Overview, registration/login/logout and links to real workspace features; paginated owned experiments |
| `/datasets` | Paginated catalog and authenticated upload, with explicit classification/license |
| `/datasets/[id]` | Authorized metadata/checksum/version selection, bounded text preview, role editor and immutable mapping history |
| `/experiments` | New/existing experiment selection, full plan editor, reasoned versions, optimistic lock and version diff |
| `/power` | Visitor-accessible prospective calculations, sensitivity curves and duration |
| `/status` | Existing API health/version diagnostics (liveness only) |

API-provided data is rendered as text, including previews and change records.
The role editor never infers assignment or allocation from preview rows. Only the
owner sees mapping controls; public/demo data stays read-only. Pagination is
20 records per page, following API ordering without inventing recency or totals.
Schemas and preview values are version-specific. Changing versions remounts the
role editor, so a mapping cannot silently move to another version.

Every write obtains the current session-bound CSRF token immediately before the
request. Cookies are included; the browser supplies Origin to the same-origin
rewrite. Multipart boundaries are browser-generated. Writes never retry, since a
connection error can follow a committed transaction. Credentials/tokens are not
persisted in local/session storage. Session identity namespaces workspace queries;
login/logout cancel and remove workspace caches and refresh session state.

The designer exposes the ExperimentPlan fields, including allocation/control,
primary/secondary/guardrail metrics, absolute harm tolerances, historical baseline,
MDE scale, significance/power, sidedness/method/correction, population, inclusion/
exclusion, dates and stopping rules. Allocations are validated, never normalized.
A referenced/locked/stale plan is protected by the existing backend. Unsaved edits
disable lock. Rejected saves preserve inputs; users can explicitly create a new
reasoned version. Locks refer to the displayed saved hash, never arbitrary client
content. Versions and server-computed diffs remain readable.

Power inputs are historical assumptions, not extracted from uploaded outcomes.
The selected unknown is omitted from requests. Multi-arm/cluster options apply to
sizing; sensitivity curves explicitly describe two-arm, unclustered planning.
Binary probabilities/absolute effects are fractions, relative effects are baseline
fractions, and means use metric units. Curve axes and result labels state units.
Target power/planned size/MDE controls also provide sensitivity assumptions.
Duration requires integer total units and daily new eligible units; it is not a
stopping rule. Full submitted inputs, engine assumptions and warnings are retained.
Per-point curve warnings are also shown above the chart. No solver, test selection,
observed-result power, or inference was added in JavaScript.

## Verification and local preview

Only development dependency added: `@playwright/test` (locked 1.65.2), justified by
the E2E acceptance requirements for these tasks. Existing runtime dependency
versions are unchanged. Tests: `e2e/product-pages.spec.ts`; config refuses a remote
base URL. Run against disposable services, not an existing user database:

```bash
# Requires Docker/PostgreSQL16 image, Node22, pnpm and local Chrome.
uv run python scripts/check_pages_e2e.py
# Alternative browser after installing its binaries:
pnpm --dir apps/web exec playwright install chromium
PAGES_E2E_CHANNEL=chromium uv run python scripts/check_pages_e2e.py
# Human review; Ctrl+C stops servers and removes the disposable database/data.
uv run python scripts/check_pages_e2e.py --preview
```

The runner creates a fresh no-volume container, migrates under an owner connection,
then runs the API as the restricted app role with temporary credentials/storage.
It builds Next with the actual local API origin, selects free loopback ports, runs
Chrome against the production server and cleans only its own services in finally.
Preview mode prints its exact URL and waits until interrupted. Its data is
**disposable**; it is not persistent development or deployment infrastructure.
Do not run concurrent Next builds: they share `.next` and its rewrite manifest.
The normal Node/lint/types/Vitest/build gate remains `make web-check`.

Five E2E scenarios cover synthetic upload/mapping, logout isolation, real hashed
pre-registration/version/diff, API-equivalent power sizing/inversion/means/cluster/
multi-arm results and real SVGs, mobile pt-BR navigation, invalid allocation,
missing CSRF and a genuinely stale second-editor hash. Real-browser axe includes
contrast for populated explorer, power and conflicting-draft flows. Unit tests
cover CSRF/multipart/no-retry, payload omission, allocation/axis validation, conflict
preservation, locked forms and localized accessible controls. No skips or altered
scientific tolerances. Exact commands/results are in HANDOFF.md.

Integration exposed and fixed two visual accessibility issues: duplicate SVG image
semantics beneath the named chart host, and insufficient primary-button hover
contrast. The SVG is decorative below its named host; the complete data table
remains accessible. Hover preserves the tested opaque primary fill. New form
boundaries use the AA-tested muted-foreground token against their backgrounds.
Dynamic dataset route hooks are enclosed by Suspense, as required by the installed
Next Cache Components runtime.

## Remaining scope

No curated public datasets are invented or seeded (T2.21). Quality/frequentist/
simulation pages remain T2.17; history/compare/settings pages remain T2.18.
Financial projections, observational identification, ratio metrics and distinct
per-metric methods remain outside this task's MVP contracts. Engine assumptions
and warnings are shown in their original English with `lang="en"`; authored UI
and core workflows are translated EN/pt-BR. The browser suite is local; broader
Compose/CI orchestration is T2.19. No hosting, remote publication or deployment.

References: [Playwright configuration](https://playwright.dev/docs/test-configuration),
[web servers](https://playwright.dev/docs/test-webserver), the installed Next16.5
page/streaming guides, [power API](power-api.md), [experiment lifecycle](experiments.md)
and [upload/mapping API](uploads.md).

Adaptive significant-digit formatting keeps small positive effect axes/table values
(e.g.0.005 and1e-12) from appearing as zero. Integer planning counts keep their
integer formatting. This is presentation only; request/result values and engine
algorithms are unchanged. Browser and unit regressions cover the small-effect case.

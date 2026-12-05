# History, documentation and settings pages (T2.18)

Acceptance defined before implementation. Dependency T2.11 DONE; consume existing
history/compare/replay/export and auth/session APIs without new inference.

- Authenticated `/history`: newest-first paginated runs, experiment/status/type
  filters, explicit selection of2…10 runs, ordered side-by-side results, server
  input differences/equality metadata. Show pending/failed/empty/permission states.
  No pooled estimate, independent-replication claim or new significance test.
- Single-run details reuse quality-first RunReport. Successful runs allow exact
  replay (no overrides, audited existing API); load/poll the newly created run.
  JSON/CSV/Markdown downloads use the existing bounded attachment API; surface
  failures, retain synthetic/provenance flags and never export source rows.
- Public `/documentation`: render repository method Markdown (headings, tables,
  formulas as authored, code, lists and reference links), allowlisted sources only,
  English source content explicitly labelled in both UI locales. No arbitrary
  filesystem path, remote document fetch, raw HTML or executable MDX. Links to
  included docs resolve locally; unsupported repository links resolve to the
  owner's repository. Unknown slugs return404. No copied statistical claims.
- `/settings`: operational locale and light/dark/system browser preferences,
  account identity/session expiry and existing current/all-session logout. Clear
  private query caches after revocation; sign-out-all requires an explicit inline
  confirmation. No server profile, password reset, deletion or retention controls
  that do not exist. Browser preferences are not claimed to sync across devices.
- EN/pt-BR labels, accessible controls/tables, mobile layout and axe checks.
  Tests cover repeated compare query keys, export errors, mismatch/incomplete
  comparisons, logout isolation and real PostgreSQL/API/worker/browser flows.
- Preserve earlier local work. No push, deployment, new backend methods/migration
  or statistical tolerance changes. Any Markdown renderer dependency must be
  justified and narrowly scoped to presentation.

## Implemented routes and contracts

`/history` consumes GET `/runs` with20-row pages, optional owned experiment,
status/type filters and explicit refresh. Selection persists across pages/filters
(up to10) and resets when the session identity changes. Compare uses repeated
`ids` query parameters in selection order, not a comma-separated string. Metadata
comes from the server; null equality means different inputs or incomplete runs,
not a failed or successful equivalence test. Active selected runs are polled;
terminal/error states stop polling. Details reuse the quality-first RunReport.

Replay POSTs an empty object to `/runs/{id}/rerun`, preserves the frozen inputs,
loads/polls the new run and refreshes history. It never silently substitutes a
changed build/source or retries a mutation. Only successful runs enable replay
and export. Downloads use same-origin cookies/no-store and the existing1MiB cap,
validate response media, retain backend errors and generate UUID-only filenames.
Blob URLs are revoked after download; problem documents are never downloaded as
results. Source rows are not included. See [run-history.md](run-history.md).

`/documentation` lists9 allowlisted statistical/reference sources;
`/documentation/{slug}` reads the authored repository Markdown on the server and
shows an English-source notice and SHA-256 fingerprint. No translation or summary
is substituted for the statistical specification. `react-markdown10.1.0` plus
`remark-gfm4.0.1` are justified presentation dependencies for CommonMark/GFM tables,
lists and code; neither adds an inference method. HTML/MDX and images are disabled,
unsafe URL schemes rejected, supported relative links remain locale-aware, and
other repository links target the owner's GitHub repository. Source Markdown is
read-only. Heading anchors are stable, table/code regions keyboard-scrollable.

The Next tracing root is the monorepo root and documentation sources are included
in server file traces. The runtime must preserve the repository layout: `apps/web`
working directory with `docs/` two levels above (also reflected in traced output).
The existing local/E2E runner already uses this layout; T2.19 must preserve it in
container packaging. Unknown slugs are rejected before filesystem access. The locale proxy guards
method routes before streaming, rewriting invalid paths to the localized404 with
an explicit HTTP404; this avoids a streamed not-found page retaining HTTP200.
Renderer references: [react-markdown](https://github.com/remarkjs/react-markdown),
[remark-gfm](https://github.com/remarkjs/remark-gfm).

`/settings` shares next-themes/browser storage and next-intl locale navigation with
the header. Hydration-safe theme selection supports light/dark/system and language
supports EN/pt-BR. Current account and actual session expiry are visible; existing
account control signs out locally, and confirmed `/auth/logout-all` invalidates all
sessions. Private queries are cancelled/removed after logout. The account email
wraps on narrow displays. These are browser preferences, not synced profile edits;
password reset, account deletion/retention and OAuth are not introduced here.

## Validation

Web unit/component checks include ordered repeated query keys, attachment media,
size/error handling,2…10 selection, replay request/409/no retry, server equality
metadata, safe Markdown/source allowlist, preferences and explicit revocation.
Real PostgreSQL/worker/Chrome checks cover source→replay→JSON/CSV/Markdown downloads,
matching/different-input comparison, filter/selection and logout isolation;
public tables/validation failures/local reference links; theme reload, locale,
pt-BR/mobile/axe and revocation in a second isolated browser context.
Existing T2.15–T2.17 browser flows remain in the runner. Exact commands/results are
recorded in HANDOFF.md. No new backend route, schema or numerical method.

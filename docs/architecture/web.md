# Web app scaffold (T2.12)

Status: implemented 2026-12-04 · Code: [apps/web](../../apps/web) · Related:
[ADR-0001](../decisions/ADR-0001-repository-structure.md),
[ADR-0002](../decisions/ADR-0002-toolchain.md),
[ADR-0008](../decisions/ADR-0008-authentication.md), NFR-07/NFR-08 in
[PROJECT_SPEC.md](../../PROJECT_SPEC.md).

## Scope

Foundation includes application shell, locale routing, theme, API transport/types
and lint/test/build gates. T2.15/T2.16 add [product pages](product-pages.md):
Overview, catalog/explorer/mapping, experiment designer and power. **System status**
moves to `/{locale}/status`, showing real API liveness (`GET /api/v1/health`) and versions
(`GET /api/v1/version`). It states that liveness does not confirm database or
worker readiness, matching the API contract. Quality/analysis and tracking pages remain T2.17–T2.18.
Design tokens, typography, states and educational hints: [design-system.md](design-system.md)
(T2.13). Charts: [charts.md](charts.md) (T2.14).

## Stack and versions

Next.js 16.5 (App Router, Turbopack, `cacheComponents`, `partialPrefetching`),
React 19.3, TypeScript 5.9 strict, Tailwind CSS 4.3, shadcn/ui 4 (Radix, `nova`
preset, neutral base), next-intl 4.16, next-themes 0.4, TanStack Query 5,
openapi-typescript 7, Vitest 5 + Testing Library + jsdom. Node 22, pnpm 11
(pinned via `packageManager`). Exact versions: `apps/web/pnpm-lock.yaml`.
No Google font download: Geist is self-hosted from the `geist` package (T2.13).
Later additions: echarts 6, geist, axe-core (dev).

## Routing and i18n

- `src/app/[locale]/layout.tsx` is the root layout; `locale` is a Next **root
  param** (`next/root-params`), consumed by next-intl's `src/i18n/request.ts`.
  `generateStaticParams` emits `en` and `pt-BR`, so both shells prerender.
- `src/proxy.ts` (Next 16's renamed middleware) runs next-intl negotiation:
  `/` → `/en` or `/pt-BR` by `Accept-Language`; unprefixed paths get the default
  locale. It skips `/api`, `/_next`, `/_vercel` and files with an extension.
- Unknown paths inside a locale hit `[...rest]` → localized `not-found.tsx`
  (`noindex`). An invalid locale segment calls `notFound()` in the layout.
- Messages: `src/messages/en.json` is the source of truth and types the keys
  (`src/i18n/global.d.ts`); `pt-BR.json` must have identical keys and ICU
  arguments (Vitest). Locale switching preserves the current path.

**NFR-08 lint for hard-coded strings** (`eslint.config.mjs`, `pnpm lint`):
`react/jsx-no-literals` forbids JSX text, and `no-restricted-syntax` forbids
literal or template values in accessible-text attributes (`aria-label`,
`aria-description`, `title`, `alt`, `placeholder`, `label`, and the localized
props added to shadcn components). Tests and test helpers are exempt. Verified
against a probe file: all four violation kinds were reported.

## Layout, theme, accessibility

- shadcn `Sidebar` (collapsible to icons; sheet on mobile), header with sidebar
  trigger, breadcrumbs, language menu and theme menu (light/dark/system via
  `next-themes`, class strategy, `suppressHydrationWarning` on `<html>`).
- Navigation is data-driven (`src/lib/navigation.ts`) and lists only implemented
  routes; breadcrumbs follow the active item's parent chain (cycle-safe).
- Landmarks: one `<main id="main-content">`, a labelled `<nav>` for the sidebar,
  a labelled breadcrumb `<nav>`, skip link, `aria-current="page"`, `html lang`
  set per locale, status region with `aria-live="polite"`.
- Local changes to vendored shadcn source (`src/components/ui`): required
  localized labels for the sidebar trigger/rail/mobile sheet, sheet close button
  and breadcrumb ellipsis; `SidebarInset` renders a `<div>` (the vendor `<main>`
  would have put the header inside, and nested the page's `<main>`); `useIsMobile`
  uses `useSyncExternalStore`. Utility `cn` uses `clsx` + `tailwind-merge`.
- Token contrast (WCAG AA) and component axe checks: T2.13. Full-page axe in a
  real browser: T2.19.

## API transport and types

- Browser calls use **same-origin** `/api/v1/*`. T2.20 replaces the build-time
  rewrite with a Node route using `EXPERIMENTLAB_API_ORIGIN` at runtime (bare
  http(s) origin; default `http://127.0.0.1:8000`). Vercel requires HTTPS and a
  server-only shared proxy secret. Only application cookies and selected headers
  are forwarded; redirects cannot leave the backend origin/API prefix. Same-origin
  preserves HttpOnly `SameSite=Lax` cookies and exact Origin/CSRF checks. Hosted
  bodies are capped at4MiB; native bodies at21MiB including20MiB upload framing.
- `scripts/export_openapi.py` builds the OpenAPI document in-process (no server,
  DB or secrets) into `apps/web/openapi.json`; `pnpm api:types` generates
  `src/lib/api/schema.d.ts`. CI fails if either is stale (`make openapi-check`
  in the engine job; regenerate-and-diff in the web job).
- `apiGet(path)` (`src/lib/api/client.ts`) is typed from the generated `paths`
  (path parameters are encoded; query strings use URLSearchParams): `credentials: "include"`, `cache: "no-store"`.
  Failures are `ApiError` with `kind`:
  `problem` (RFC 9457 body: status, detail, request ID shown to the user),
  `network` (no HTTP response), `unavailable` (5xx without a problem body, e.g.
  the proxy cannot reach a stopped API: it returns a generic503 problem), `invalid_response`.
  Aborts propagate unchanged. T2.15/T2.16 add cookie/CSRF-aware writes without
  automatic retries or credential persistence; see product-pages.md.
- TanStack Query: one client per browser session; `staleTime` 30 s; retries only
  network/5xx failures (max 2); never 4xx, including 429 (would deepen limits);
  mutations never retry. Health polls every 30 s.

## Operational notes for T2.19/T2.20

- Native Next proxying still groups client IPs at the Next server; local Compose
  uses its isolated Nginx gateway instead. On Vercel, the Node proxy authenticates
  the platform-overwritten client IP with a shared secret; demo API rejects direct
  unsigned access except process health. See deployment.md for the trust boundary.
- Unsafe requests still need the exact web origin in the API's
  `CORS_ALLOWED_ORIGINS` (Origin check), even when proxied same-origin.
- Message catalogs are sent whole to the client (small today); scope them per
  namespace if they grow.

## Verification (2026-12-04)

`pnpm check`: ESLint (0 warnings), Prettier, `next typegen` + `tsc`, Vitest
(32 tests: catalogs, API client classification, retry policy, navigation model,
shell landmarks/labels in EN and pt-BR, status success/problem/unavailable/network),
production build (static `/en`, `/pt-BR`). Real smoke with `next start` and a
local uvicorn API: `/` 307 → `/en` (or `/pt-BR` with a pt `Accept-Language`),
rewritten `/api/v1/health` and `/version` returned the API JSON, localized pages
and 404s rendered in headless Chrome, and a stopped API produced the
`unavailable` message.

T2.17 adds `/quality`, `/analysis` and `/simulation`, real-worker polling,
quality-first reporting and synthetic Monte Carlo summaries. See
[analysis-pages.md](analysis-pages.md) for routes, API contracts and boundaries.

T2.18 completes `/history`, `/documentation` (with allowlisted method detail routes)
and `/settings`. Repeated query parameters and bounded authenticated attachment
transport extend the existing typed API client. Source Markdown is server-rendered
through react-markdown/remark-gfm; monorepo file tracing includes its repository
sources. Contracts, persistence and remaining boundaries:
[tracking-pages.md](tracking-pages.md).


T2.19 resolves the local rewrite/IP concern with an isolated same-origin gateway:
`/api` goes directly to API, forwarded headers are replaced and only the discovered
gateway peer is trusted. Standalone Next packaging includes fonts/static/method
sources; container E2E runs in CI. See [compose.md](compose.md). Public proxy/TLS
configuration remains part of T2.20.

T2.20 public transport is now deployed: Vercel uses the authenticated Node proxy
to Render Free, with Secure cookies and actual client-IP forwarding. Public
HTTPS/CSRF/forged-header and real worker/restart persistence smoke passed. The
canonical URL, resource limits and evidence are in deployment.md and HANDOFF.md.

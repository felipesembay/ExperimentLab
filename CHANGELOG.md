# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning: SemVer once code exists.

## [Unreleased]

### Added
- 2026-12-04 — T2.13: themed design tokens, self-hosted Geist typography, localized feedback/status/glossary components, WCAG AA token checks and component axe tests.
- 2026-12-04 — T2.14: ECharts confidence/forest, prospective power, variant-rate and quality components, accessible tables and ten synthetic SVG snapshots. Review escaped custom HTML tooltip text and added two regressions; web198tests/11files and production build passed.
- 2026-12-04 — T2.12: `apps/web` Next.js 16 App Router scaffold — TypeScript strict, Tailwind 4, shadcn/ui (Radix), next-intl EN/pt-BR (root-param locale, Accept-Language redirect), light/dark/system theme, collapsible sidebar, breadcrumbs, skip link, TanStack Query, same-origin `/api/v1` rewrite and a typed API client generated from the API's OpenAPI (`scripts/export_openapi.py`, openapi-typescript) with RFC 9457 error classification. Single real route: System status (health/version). ESLint i18n rules for JSX text and accessible names, 32 Vitest tests, CI web job and OpenAPI drift checks.
- 2026-12-04 — T2.11: scoped run history/filtering, side-by-side comparison, exact frozen-input replay with source audit and JSON/CSV/Markdown attachments. Same-seed proportion/bootstrap/permutation replay verified through actual workers; text formula/Markdown protections, classifications and 1 MiB cap retained. Full gate602 tests, API437 (91.07%), fastMC9.
- 2026-12-04 — T2.10: scoped experiment lifecycle, concurrent plan versions, hash locks, diff/audit and deterministic evidence-based decisions. Alembic0006 independently guards primary MDE/guardrail clearance and current locked plans; referenced drafts cannot be retroactively locked or edited. 31 policy/lifecycle/security cases; no dependencies or statistical tolerance changes.
- 2026-12-04 — T2.9: durable quality/frequentist execution, owner-scoped enqueue/poll, frozen input/build provenance, typed engine results and fenced atomic report/audit publication. Alembic0005 confirmation/ship safety; explicit methods/multiplicity families and bounded workloads. Deterministic EN/pt-BR reporting distinguishes raw tail probabilities from adjusted family decisions; 45 computation/integration/reporting tests; numerical formulas/tolerances unchanged.
- 2026-12-04 — T2.8: prospective power endpoints for proportions/means (sample size, power, MDE), multi-arm corrections/allocation, cluster sizing, duration and bounded curves. Typed engine-result envelopes preserve assumptions/warnings; public computations retain pre-auth CSRF/Origin/rate protections without business persistence. 74 numerical/security HTTP cases; no engine formula, dependency or numerical tolerance change.
- 2026-12-04 — T2.7: authenticated bounded CSV/Parquet uploads, zstd/checksum registration with atomic audit, authorized catalog/detail/display-safe previews, immutable validated column mappings and typed multipart/OpenAPI contracts. Per-process upload capacity and 76 synthetic fuzz/edge/isolation tests; no row cleaning or statistical conclusions.
- 2026-12-04 — T2.6: Argon2id registration/login, PostgreSQL opaque sessions and rate limits (Alembic 0004), session rotation/revocation/expiry, CSRF/Origin/CORS enforcement, trusted HTTP actors and read-only demo workspace. 35 security/migration/configuration tests; same-site browser deployment and deferred email/lifecycle boundaries documented.
- 2026-12-04 — T2.5: content-addressed Parquet storage with local atomic publication, optional S3 SDK/conditional writes, verified snapshots, bounded streaming and 34 unit/contract tests. SDK-compatible dateutil resolution and provider/lifecycle boundaries documented.
- 2026-12-04 — T2.4: PostgreSQL JobQueue and standalone worker with atomic job/run completion, fenced leases, owner concurrency, heartbeats, hard timeout, retry/recovery, safe logging and isolated processes; Alembic 0003 and 39 additional verification cases.
- 2026-12-04 — T2.3: actor-scoped SQLAlchemy repositories for all metadata resources, atomic ownership/reference checks, public metadata read-only policy, generic missing/foreign 404 errors, and 59 PostgreSQL isolation tests.
- 2026-12-04 — T2.2: PostgreSQL metadata schema, reversible Alembic migrations, locked-plan update protection, restricted runtime/audit permissions, real PostgreSQL migration/integrity tests and CI service. Database setup and role separation documented.
- 2026-12-04 — Phase 2 T2.1: FastAPI API workspace member, environment settings, structured request logs, RFC 9457 errors, health/version, OpenAPI/Swagger, API contract/privacy tests and CI coverage gate.
- 2026-12-04 — MIT license. Verified bibliography (R01–R22) and primary sources for implemented methods (R24–R31).
- 2026-12-03 — Phase 1 statistical engine `experimentlab` 0.1.0: result contracts (JSON Schemas), power analysis, binary/continuous tests, bootstrap/permutation, multiplicity corrections, data-quality suite (DQ-01…DQ-12, SRM, SMD), simulation & Monte Carlo validation, EN/pt-BR deterministic interpretations, dataset manifests and bronze→silver ingestion, notebooks for Marketing A/B and Cookie Cats, validation report.
- 2026-12-03 — Phase 0 planning: specification, architecture, ADR-0001…0010, data catalog and dataset manifests, MVP statistical specifications, validation protocol, roadmap, backlog and agent continuity documents.

### Changed
- 2026-12-04 — Published T2.1–T2.2 to GitHub. Corrected initial commit author/committer to Felipe Sembay and removed Claude coauthorship, preserving its file tree. Repository-local Git identity uses the owner's GitHub noreply address.
- 2026-12-03 — ADR-0001…0010 accepted by owner. Practical-significance categories gain `significant_practical_uncertain`.

### Known issues
- Bootstrap BCa under-covers for skewed mean differences at n = 200/arm (0.924–0.927 vs 0.95 nominal); documented in docs/statistics/validation-protocol.md §5.

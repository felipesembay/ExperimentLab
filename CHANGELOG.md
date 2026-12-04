# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning: SemVer once code exists.

## [Unreleased]

### Added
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

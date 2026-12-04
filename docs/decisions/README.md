# Architecture Decision Records

Format: lightweight MADR (Context · Options · Decision · Consequences). Status: `Proposed` (needs owner approval) · `Accepted` · `Superseded by ADR-XXXX`.

| ADR | Title | Status |
|---|---|---|
| [0001](ADR-0001-repository-structure.md) | Monorepo structure | Accepted |
| [0002](ADR-0002-toolchain.md) | Python 3.12 + uv, Node 22 + pnpm | Accepted |
| [0003](ADR-0003-single-engine-library.md) | Single engine library with subpackages and extras | Accepted |
| [0004](ADR-0004-storage.md) | PostgreSQL for metadata, Parquet for data, no DVC in MVP | Accepted |
| [0005](ADR-0005-job-queue.md) | Postgres-backed job queue | Accepted |
| [0006](ADR-0006-charting-library.md) | Apache ECharts for charts | Accepted |
| [0007](ADR-0007-backend-hosting.md) | Backend hosting for the public demo | Accepted (recommendation approved 2026-12-03) |
| [0008](ADR-0008-authentication.md) | Authentication approach | Accepted (recommendation approved 2026-12-03) |
| [0009](ADR-0009-deterministic-interpretation.md) | Deterministic interpretations; LLM as later layer | Accepted |
| [0010](ADR-0010-causal-dependency-policy.md) | Dependency policy for causal / uplift libraries | Accepted |

Owner approved the Phase 0 plan on 2026-12-03.

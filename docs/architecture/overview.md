# Architecture Overview

Status: accepted architecture; T2.1–T2.11 API, persistence, auth, uploads/mapping, power, analysis jobs, experiments and history implemented; T2.12–T2.14 web scaffold, design system and chart library implemented · 2026-12-04 · Decisions: [ADRs](../decisions/)

## 1. Guiding structure

Clean Architecture with four rings:

1. **Domain / engine** (`packages/core/src/experimentlab/`): pure Python, NumPy/SciPy/statsmodels/pandas. No I/O frameworks, no DB, no HTTP. Deterministic given inputs + seed.
2. **Application services** (`apps/api/src/experimentlab_api/services/`): use cases (create plan, lock plan, run analysis, export) orchestrating engine + repositories.
3. **Adapters**: FastAPI routers, SQLAlchemy repositories, Parquet storage, job worker, (later) LLM providers, MLflow.
4. **Frontend** (`apps/web`): Next.js; talks only to the public API. Scaffold (T2.12): [web.md](web.md); design system (T2.13): [design-system.md](design-system.md); charts (T2.14): [charts.md](charts.md).

Import rules (enforced with `import-linter` in CI): engine imports nothing from api; api routers do not import engine directly (only via services).

Queue/worker implementation (T2.4), transaction/lease semantics and operation:
[jobs.md](jobs.md). Statistical handlers and analysis endpoints remain T2.9.
Local/S3 storage contract (T2.5), configuration and verification: [storage.md](storage.md).

Authentication/session/CSRF/rate/demo contracts (T2.6): [authentication.md](authentication.md).

Upload/preview/mapping contracts and budgets (T2.7): [uploads.md](uploads.md).

Prospective power HTTP contracts and bounds (T2.8): [power-api.md](power-api.md).

Durable quality/frequentist run contracts and confirmation safety (T2.9):
[analysis-runs.md](analysis-runs.md).

## 2. System architecture

```mermaid
flowchart TB
  subgraph Client
    B[Browser]
  end
  subgraph Vercel["Vercel (Hobby) — frontend only"]
    W[Next.js app<br/>App Router, TS, Tailwind, shadcn/ui, ECharts, next-intl]
  end
  subgraph Backend["Container host (free tier, TBD ADR-0007)"]
    A[FastAPI API<br/>auth, validation, rate limit]
    WK[Worker process<br/>Postgres job queue]
    E[(experimentlab engine<br/>library)]
    A --> E
    WK --> E
  end
  subgraph Data
    PG[(PostgreSQL<br/>Neon free / local Docker<br/>metadata, runs, audit, jobs)]
    OS[(Object storage<br/>local volume / S3-compatible<br/>Parquet datasets & artifacts)]
  end
  subgraph Offline["Offline / batch (local or Databricks Free)"]
    P[Pipelines: ingestion, medallion,<br/>Spark for Criteo]
    ML[MLflow (Phase 5)]
  end
  LLM[LLM providers via adapter<br/>(Phase 7)]
  B --> W -->|HTTPS JSON| A
  A --> PG
  WK --> PG
  A --> OS
  WK --> OS
  P --> OS
  P --> PG
  WK -.-> ML
  A -.-> LLM
```

## 3. Component diagram (MVP)

```mermaid
flowchart LR
  subgraph core["experimentlab (library)"]
    C1[contracts<br/>Pydantic result models]
    C2[stats.proportions / stats.means<br/>stats.nonparametric / stats.bootstrap<br/>stats.multiple_testing / stats.effect_sizes]
    C3[power]
    C4[quality<br/>SRM, balance, integrity]
    C5[simulation<br/>generators + Monte Carlo]
    C6[interpretation<br/>deterministic templates]
    C7[datasets<br/>catalog manifests, loaders, checksums]
    C2 --> C1
    C3 --> C1
    C4 --> C1
    C6 --> C1
    C5 --> C2
  end
  subgraph api["experimentlab_api"]
    R[routers v1] --> S[services]
    S --> REPO[repositories SQLAlchemy]
    S --> ST[storage Parquet/DuckDB]
    S --> J[jobs enqueue]
    WRK[worker] --> S
  end
  S --> core
  subgraph web["apps/web"]
    UI[pages] --> Q[TanStack Query hooks] --> TS[generated TS types from OpenAPI]
  end
  Q -->|REST| R
```

## 4. Data flow — analysis of an uploaded dataset

```mermaid
sequenceDiagram
  participant U as User (web)
  participant API
  participant ST as Object storage
  participant DB as Postgres
  participant WK as Worker
  U->>API: POST /datasets/uploads (CSV)
  API->>API: validate size/type/encoding, sniff schema
  API->>ST: write Parquet (zstd) + sha256
  API->>DB: dataset + dataset_version
  U->>API: PUT /dataset-versions/{id}/mapping
  U->>API: POST /experiments/{id}/runs {type: quality}
  API->>DB: insert job (queued)
  WK->>DB: claim job (FOR UPDATE SKIP LOCKED)
  WK->>ST: read Parquet (DuckDB/pandas)
  WK->>WK: engine.quality.run_checks()
  WK->>DB: quality_report + run result + audit
  U->>API: GET /runs/{id} (poll / TanStack Query)
  U->>API: POST /experiments/{id}/runs {type: frequentist}
  Note over WK: blocked from "confirmatory" tag if quality=invalid
```

Public datasets follow the same flow except ingestion is done by `scripts/ingest_public.py` from a manifest (download → checksum → bronze raw copy → silver Parquet → registration).

## 5. Data model (PostgreSQL, MVP)

```mermaid
erDiagram
  USERS ||--o{ DATASETS : owns
  USERS ||--o{ EXPERIMENTS : owns
  DATASETS ||--|{ DATASET_VERSIONS : has
  DATASET_VERSIONS ||--o{ COLUMN_MAPPINGS : has
  EXPERIMENTS ||--|{ PLAN_VERSIONS : has
  EXPERIMENTS ||--o{ ANALYSIS_RUNS : has
  PLAN_VERSIONS ||--o{ ANALYSIS_RUNS : "analysed under"
  DATASET_VERSIONS ||--o{ ANALYSIS_RUNS : "input of"
  COLUMN_MAPPINGS ||--o{ ANALYSIS_RUNS : uses
  ANALYSIS_RUNS ||--o| QUALITY_REPORTS : produces
  ANALYSIS_RUNS ||--o{ ARTIFACTS : produces
  EXPERIMENTS ||--o{ DECISIONS : records
  JOBS ||--o| ANALYSIS_RUNS : executes
  USERS {
    uuid id PK
    text email UK
    text password_hash
    text locale
    timestamptz created_at
    timestamptz deleted_at
  }
  DATASETS {
    uuid id PK
    uuid owner_id FK "null = public"
    text name
    text source "upload|public|synthetic"
    text classification "experimental|observational|synthetic"
    text license
  }
  DATASET_VERSIONS {
    uuid id PK
    uuid dataset_id FK
    int version
    text storage_uri
    char64 sha256
    bigint row_count
    jsonb schema
    jsonb provenance
  }
  COLUMN_MAPPINGS {
    uuid id PK
    uuid dataset_version_id FK
    jsonb mapping
  }
  EXPERIMENTS {
    uuid id PK
    uuid owner_id FK
    text name
    text status "draft|locked|running|analysed|decided|archived"
  }
  PLAN_VERSIONS {
    uuid id PK
    uuid experiment_id FK
    int version
    jsonb plan "ExperimentPlan"
    char64 content_hash
    timestamptz locked_at
    text change_reason
  }
  ANALYSIS_RUNS {
    uuid id PK
    uuid experiment_id FK
    uuid plan_version_id FK
    uuid dataset_version_id FK
    text run_type "quality|frequentist|power|simulation"
    text method
    jsonb params
    bigint seed
    text engine_version
    text git_sha
    char64 lock_hash
    text status "queued|running|succeeded|failed"
    bool confirmatory
    jsonb result "AnalysisResult"
    jsonb warnings
    int duration_ms
    uuid created_by FK
  }
  QUALITY_REPORTS {
    uuid id PK
    uuid run_id FK
    text overall_status
    jsonb checks
  }
  ARTIFACTS {
    uuid id PK
    uuid run_id FK
    text kind
    text storage_uri
    char64 sha256
  }
  DECISIONS {
    uuid id PK
    uuid experiment_id FK
    uuid run_id FK
    text decision
    text rationale
    uuid decided_by FK
  }
  JOBS {
    uuid id PK
    text kind
    jsonb payload
    text status
    int attempts
    timestamptz run_after
    text error
  }
  AUDIT_LOG {
    bigint id PK
    uuid actor_id
    text entity
    uuid entity_id
    text action
    jsonb before
    jsonb after
    timestamptz at
  }
```

`AUDIT_LOG` is append-only (DB role without UPDATE/DELETE on that table). `PLAN_VERSIONS` rows with `locked_at` are immutable (trigger rejects updates).

T2.2 implementation, concrete columns/constraints, role bootstrap, lifecycle deletion
semantics and migration/test commands: [database.md](database.md). The Alembic
schema includes composite run/plan/mapping FKs and the ADR-0005 job lifecycle fields.
Repositories use synchronous SQLAlchemy 2/psycopg transactions (T2.3).
Ownership/public-access rules, transaction boundaries and integration tests:
[repositories.md](repositories.md). Authentication/session wiring is implemented in [T2.6](authentication.md).

## 6. API contracts (v1, MVP)

T2.1 implementation: [API operation and contracts](../../apps/api/README.md). System/auth, T2.7 upload/catalog/detail/preview/mapping T2.8 power and T2.9 run enqueue/poll routes are implemented; profiling, experiment/plan/decision, history/export and lifecycle routes below remain planned.

Base path `/api/v1`. JSON; errors use RFC 9457 `application/problem+json`. OpenAPI generated by FastAPI; TS client types generated with `openapi-typescript`.

| Method | Path | Purpose | Sync/async |
|---|---|---|---|
| GET | `/health`, `/version` | liveness, engine/git version | sync |
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | session (ADR-0008) | sync |
| POST | `/power/two-proportions` | solve n / MDE / power | sync |
| POST | `/power/two-means` | idem | sync |
| POST | `/power/multi-arm` | idem with α adjustment | sync |
| POST | `/power/curve` | series for charts | sync |
| POST | `/power/duration` | duration from traffic | sync |
| GET | `/datasets` | public + own | sync |
| GET | `/datasets/{id}` | metadata + catalog card | sync |
| POST | `/datasets/uploads` | multipart upload | sync (≤ limit) |
| GET | `/dataset-versions/{id}/preview?limit=` | first rows + schema | sync |
| GET | `/dataset-versions/{id}/profile` | column profiles | async job |
| PUT | `/dataset-versions/{id}/mapping` | column mapping | sync |
| CRUD | `/experiments`, `/experiments/{id}` | experiment | sync |
| POST | `/experiments/{id}/plan-versions` | new draft version | sync |
| POST | `/experiments/{id}/plan-versions/{v}/lock` | pre-register | sync |
| GET | `/experiments/{id}/plan-versions/{a}/diff/{b}` | diff | sync |
| POST | `/experiments/{id}/runs` | `{run_type, method, params, dataset_version_id, mapping_id, seed?}` → 202 + run id | async |
| GET | `/runs/{id}` | status + result | sync |
| POST | `/runs/{id}/rerun` | reproduce | async |
| GET | `/runs/{id}/export?format=json|csv|md` | export | sync |
| GET | `/experiments/{id}/runs` · `/runs?compare=a,b` | history / compare | sync |
| POST | `/experiments/{id}/decisions` | record decision (rule-checked) | sync |
| GET | `/experiments/{id}/audit` | audit trail | sync |
| POST | `/simulations` | Monte Carlo job (bounded) | async |
| DELETE | `/me` | account + data deletion | async |

Example — `POST /power/two-proportions`:
```json
{ "solve_for": "n", "baseline": 0.10, "mde": {"type": "relative", "value": 0.05},
  "alpha": 0.05, "power": 0.8, "sidedness": "two-sided", "allocation_ratio": 1.0 }
```
Response contains `n_control, n_treatment, n_total, method: "normal_approx_unpooled"`, formula reference, and assumptions.

## 7. Processing strategy
- **Sync** in API: power calculations, small previews, CRUD.
- **Async jobs** (worker): profiling, quality checks, analyses, bootstrap/permutation, simulations, exports > 1 MB. Timeouts and per-user concurrency limits.
- **Offline batch**: public dataset ingestion; Criteo medallion pipeline (Polars/DuckDB/PySpark, Phase 6); uplift training (Phase 5). Results published as gold Parquet + registered runs; the public app reads precomputed results.
- Engine reads data as Arrow-backed pandas or NumPy arrays. Polars/DuckDB used for I/O and aggregation where large.

## 8. Storage strategy
| Data | Store | Notes |
|---|---|---|
| Users, experiments, plans, runs, audit, jobs | PostgreSQL 16 | Alembic migrations; JSONB for results |
| Datasets | Parquet (zstd) under `data/` locally; S3-compatible bucket in demo (Cloudflare R2 free tier candidate — needs approval) | Content-addressed by sha256 |
| Raw public files | `data/bronze/` local only, gitignored | Re-downloadable; checksum in manifest |
| Model artifacts | MLflow (Phase 5) on local filesystem/SQLite; promoted artifacts to object storage | Not duplicated in Postgres; Postgres keeps only `mlflow_run_id` references |
| Synthetic data | Generated on demand from seed; stored only if needed with `classification=synthetic` | |

## 9. Testing strategy
| Layer | Tooling | Gate |
|---|---|---|
| Engine unit | pytest, hypothesis (property-based) | every PR |
| Reference validation | pytest vs SciPy/statsmodels/closed forms, tolerances per validation protocol | every PR |
| Monte Carlo validation | pytest marker `mc`; fast subset (≤ 60 s) per PR, full suite nightly/manual | fast subset on PR |
| API | pytest + httpx + Postgres via Testcontainers or compose service | every PR |
| Migrations | Alembic upgrade/downgrade on empty DB | every PR |
| Frontend unit | Vitest + Testing Library | every PR |
| E2E | Playwright smoke (design → upload → quality → analysis → export) + axe | every PR (smoke) |
| Security | `pip-audit`, `pnpm audit`, bandit, CodeQL (free on public repos), upload fuzz cases | every PR / weekly |
| Performance | pytest-benchmark for engine hot paths; k6 optional later | manual/nightly |

## 10. Deployment strategy
- **Local**: `docker compose up` → postgres, api, worker, web. `uv run` / `pnpm dev` for development.
- **CI**: GitHub Actions (lint: ruff, mypy --strict on core, eslint, tsc; tests; build images). No deploy until owner approves hosting.
- **Demo**: frontend on Vercel Hobby; API + worker as one container (two processes) on a free container host (ADR-0007 pending); Neon free Postgres; object storage free tier. Demo mode: curated datasets, uploads only for authenticated users with tight limits.
- **Batch**: local machine or Databricks Free Edition (optional), outputs uploaded as gold artifacts.

## 11. Security strategy
- AuthN: (ADR-0008 accepted, T2.6 implemented) — backend-owned auth with argon2id password hashes and HttpOnly, Secure, SameSite=Lax session cookie; CSRF token for state-changing requests.
- AuthZ: every query scoped by `owner_id`; repository layer requires an actor; tests assert cross-user access returns 404.
- Input validation: Pydantic on all bodies; upload allowlist (CSV/Parquet), magic-byte check, size/row/column caps, CSV formula-injection neutralisation on export.
- SQL injection: SQLAlchemy parameterised queries only; DuckDB queries never interpolate user strings (column names validated against schema allowlist and quoted).
- XSS: React escaping; no `dangerouslySetInnerHTML`; Markdown export rendered with sanitiser.
- Rate limiting: per-IP and per-user (slowapi or middleware), job concurrency caps.
- Secrets: env vars only; `.env.example`; gitleaks in CI.
- Logs: structlog JSON; redaction processor for emails/tokens; no dataset rows in logs.
- Privacy: account deletion cascades to datasets/runs; retention policy for uploads (e.g. 30 days idle in demo — to approve); LGPD/GDPR notes in docs.

Product flows (T2.15/T2.16), session-aware mutations and isolated browser checks:
[product-pages.md](product-pages.md).

Quality/frequentist pages and bounded synthetic simulation jobs (T2.17):
[analysis-pages.md](analysis-pages.md), with statistical adapter assumptions in
[simulation-lab.md](../statistics/simulation-lab.md).

History/compare/replay/export UI, public method reader and browser/session settings
(T2.18): [tracking-pages.md](tracking-pages.md).


Local container packaging/readiness, trusted same-origin gateway and CI E2E
(T2.19): [compose.md](compose.md). Public deployment remains T2.20.

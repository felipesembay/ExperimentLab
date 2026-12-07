# Cost & Environment Plan

Free-tier terms change often. Figures marked *verify* must be re-checked on provider pages before any decision (ADR-0007). No paid service is contracted without owner approval.

## Environments
| Environment | Purpose | Where | Cost |
|---|---|---|---|
| Local | Development, tests, heavy batch (Criteo), model training | Owner's machine (16 cores, 31 GB RAM, RTX 4060) + Docker | US$ 0 |
| Dev/CI | Lint, tests, image builds | GitHub Actions (free for public repos; limited minutes for private — verify) | US$ 0 |
| Public demo | Portfolio demo with curated datasets and light on-demand analyses | Vercel Hobby (frontend) + free container host (API/worker) + Neon free (Postgres) + free object storage | US$ 0 target |
| Distributed processing | Spark demonstration | Local `local[*]` Spark; optional Databricks Free Edition (serverless only, daily quotas, non-commercial — verified 2026-12-03 on Databricks docs) | US$ 0 |

## Cost drivers & guards
| Driver | Guard |
|---|---|
| Container RAM/CPU | Demo mode, job timeouts, per-user concurrency 1, demo server caps:1,000 replications /1M generated units;2,000 analysis resamples;100k rows |
| Postgres storage | Metadata only; results JSON compact; public uploads/registration closed; global20 jobs/rolling24h |
| Object storage | Parquet zstd; curated datasets only in demo; public uploads closed;20 MB /200k rows native default |
| Data transfer | Serve aggregated results, not raw rows; preview limited to 100 rows |
| LLM APIs (Phase 7) | Ollama locally; hosted providers behind `LLM_MONTHLY_BUDGET_USD` hard cap + token/cost tracking; demo caches answers per result hash |
| Databricks | Optional only; outputs exported to Parquet and served from object storage |
| Domain (optional) | ~US$ 10–15/year if owner wants a custom domain (verify) |

## Estimated recurring cost
Baseline: **US$ 0/month**. Optional: LLM API usage with owner-defined cap (suggest ≤ US$ 5/month), custom domain.

T2.20 owner-approved target: Vercel Hobby + Render Free + Neon Free, no payment
method/paid resources. Provider terms and exact operational boundaries are recorded
in [deployment.md](../architecture/deployment.md). Public deployment is live at https://experimentlab-six.vercel.app; actual managed
DB/S3/runtime smoke and restart persistence passed. Database and object storage
use separate free_v3 Neon projects (Oregon/Ohio); the object project's default DB
is unused/not polled. Render autodeploy is off; Hobby/no card confirmed by owner.
These plans enforce the zero-paid-service baseline; idle/quota suspension is
expected. No claim of unlimited usage or availability.

T2.21 uses these same resources; no additional paid service. The public worker
recycles its supervisor after each job to bound retained numerical-library memory.
The revised two-job100k-row512MiB/0.1CPU probe passed with zero OOM kills; this
is workload-specific evidence, not unlimited capacity. Catalog/license details:
[curation.md](../architecture/curation.md).

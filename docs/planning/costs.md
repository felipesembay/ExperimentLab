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
| Container RAM/CPU | Demo mode, job timeouts, per-user concurrency 1, MC replications capped in UI (≤ 20k) |
| Postgres storage | Metadata only; results JSON compact; retention for demo uploads |
| Object storage | Parquet zstd; curated datasets only in demo; uploads capped (20 MB / 200k rows default) |
| Data transfer | Serve aggregated results, not raw rows; preview limited to 100 rows |
| LLM APIs (Phase 7) | Ollama locally; hosted providers behind `LLM_MONTHLY_BUDGET_USD` hard cap + token/cost tracking; demo caches answers per result hash |
| Databricks | Optional only; outputs exported to Parquet and served from object storage |
| Domain (optional) | ~US$ 10–15/year if owner wants a custom domain (verify) |

## Estimated recurring cost
Baseline: **US$ 0/month**. Optional: LLM API usage with owner-defined cap (suggest ≤ US$ 5/month), custom domain.

# Roadmap

Last update: 2026-12-03 · Effort in focused engineering hours (estimates, ±30 %). Detailed tasks: [TASKS.md](TASKS.md).

Rule: a phase starts only after its predecessor's **exit criteria** are met and the owner approves.

Progress (2026-12-04): M1 complete; owner authorized Phase 2. T2.1 API skeleton, T2.2 PostgreSQL schema/migrations and T2.3 actor-scoped
repositories, T2.4 queue/worker, T2.5 object storage, T2.6 authentication, T2.7 upload/mapping, T2.8 power, T2.9 analysis runs, T2.10 experiment/plan/decisions, T2.11 history/replay/exports and T2.12 web scaffold, T2.13 design system and T2.14 charts and T2.15/T2.16 data/designer/power pages and T2.17 quality/analysis/basic simulation pages are DONE; T2.18 history/compare/docs/settings pages are also DONE; T2.19 Compose/E2E/CI is DONE; T2.20 deployment awaits explicit owner authorization and provider verification. Public deployment remains gated by
explicit authorization at T2.20.

## Overview

| Phase | Name | Key deliverables | Depends on | Effort (h) | Milestone |
|---|---|---|---|---|---|
| 0 | Discovery & architecture | Spec, architecture, ADRs, catalog, backlog | — | 14 (done) | **M0** plan approved |
| 1 | Statistical engine | `experimentlab` core: contracts, power, proportions/means tests, bootstrap/permutation, multiplicity, quality/SRM, simulation, interpretation templates; validation suite; Marketing A/B + Cookie Cats ingestion & notebooks; CI | M0 | ~112 | **M1** engine validated |
| 2 | MVP web | FastAPI + Postgres + worker; auth; upload & mapping; designer + pre-registration; power UI; quality UI; frequentist UI; history/rerun; export JSON/CSV/MD; Next.js UI EN/pt-BR, dark/light; Docker Compose; CI; demo deploy (after hosting approval) | M1, ADR-0007/0008 | ~179 | **M2** public demo |
| 3 | Advanced experimentation | A/B/n (ANOVA, Welch ANOVA, KW, Tukey, Games–Howell, Dunn), TOST/non-inferiority, cluster-robust & delta method, Bayesian (Beta-Binomial, continuous models, PyMC), sequential (GST, alpha spending, mSPRT/confidence sequences), CUPED/regression adjustment, Simulation Lab advanced; Fast Food + ab_data | M2 | ~150 | **M3** |
| 4 | Causal inference | Estimands ATE/ATT/ATC/CATE/ITT, regression adj., PSM, IPW, AIPW, DML; diagnostics (overlap, balance, sensitivity); DoWhy refuters; synthetic confounded benchmarks | M3 (variance/regression utils) | ~95 | **M4** |
| 5 | Uplift modelling | Hillstrom + Criteo; S/T/X/R/DR learners, causal forest; Qini/AUUC/uplift@k/policy value; Optuna tuning; MLflow tracking + registry; model cards | M4 | ~115 | **M5** |
| 6 | Data engineering | Medallion pipeline for Criteo in pandas/Polars/DuckDB/PySpark; Pandera checks; benchmarks with hardware record; Databricks notebooks (Free Edition); lineage | M1 (can run in parallel with 3–5 after M2) | ~75 | **M6** |
| 7 | Business & AI | Business impact with uncertainty propagation & scenarios; executive/technical reports (HTML/PDF); provider-agnostic AI analyst with structured outputs, guardrails, evals, token/cost tracking | M3 (+M5 for uplift ROI) | ~85 | **M7** |
| 8 | Online experimentation | Assignment service (deterministic hashing, namespaces, mutual exclusion), feature flags, event ingestion (assignment/exposure/outcome), Python & TS SDKs, CineMatch integration | M2, M3 (sequential) | ~100 | **M8** |
| 9 | Production readiness | Security hardening, OTel, performance, docs site, portfolio case study | all | ~55 | **M9** |
| | **Total** | | | **≈ 980 h** | |

At ~15 h/week ≈ 15–16 months; at ~25 h/week ≈ 9–10 months. MVP (M2) ≈ 290 h after M0 (≈ 4–5 months at 15 h/week).

## Critical path (to MVP)

```mermaid
flowchart LR
  A[T1.1 repo & tooling] --> B[T1.2 result contracts]
  B --> C[T1.4 proportions] & D[T1.5 means] & E[T1.3 power]
  A --> F[T1.8 simulation core]
  C & D & E & F --> G[T1.11 validation suite]
  B --> H[T1.9 quality & SRM]
  C & D --> I[T1.10 interpretation]
  G & H & I --> M1((M1))
  M1 --> J[T2.1 API skeleton + DB] --> K[T2.4 jobs/worker] --> L[T2.9 analysis runs]
  J --> N[T2.6 auth & isolation] --> O[T2.7 upload & mapping] --> L
  L --> P[T2.17 frequentist UI] --> Q[T2.19 E2E + compose] --> R[T2.20 deploy] --> M2((M2))
```

Off-critical-path in Phase 1: dataset ingestion (T1.12–T1.13) and notebooks (T1.14) can run in parallel after T1.2.

## Phase exit criteria
- **M1**: all MVP methods implemented; reference + fast MC tests green; full MC run report committed; coverage ≥ 95 % on core stats; notebooks for Marketing A/B and Cookie Cats run end-to-end from manifests; CI green.
- **M2**: PROJECT_SPEC §7 acceptance criteria met.
- Later milestones: defined in detail at phase start (TASKS updated then), to avoid speculative planning.

## Epics (backlog structure)

| Epic | Phase | Features |
|---|---|---|
| E1 Engine foundations | 1 | contracts, RNG/seeding, packaging, CI |
| E2 Power analysis | 1–2 | formulas, curves, API, UI |
| E3 Frequentist inference | 1–3 | binary, continuous, multiplicity, A/B/n, TOST, cluster |
| E4 Data quality | 1–2 | integrity checks, SRM, balance, severity, UI |
| E5 Simulation lab | 1–3 | generators, Monte Carlo, peeking demo, UI |
| E6 Data ingestion & catalog | 1–2 | manifests, loaders, upload, mapping |
| E7 Experiment management | 2 | design, pre-registration, versions, audit, decisions |
| E8 Tracking & reproducibility | 2 | runs, rerun, compare, provenance |
| E9 Web platform | 2 | API, auth, worker, frontend, i18n, a11y |
| E10 Delivery | 2, 9 | Docker, CI/CD, deploy, observability |
| E11 Bayesian | 3 | |
| E12 Sequential | 3 | |
| E13 Variance reduction | 3 | |
| E14 Causal inference | 4 | |
| E15 Uplift & MLOps | 5 | |
| E16 Data engineering at scale | 6 | |
| E17 Business impact & reports | 7 | |
| E18 AI analyst | 7 | |
| E19 Online experimentation & SDK | 8 | |

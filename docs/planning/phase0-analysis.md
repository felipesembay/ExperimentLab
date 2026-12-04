# Phase 0 — Critical Analysis of the Scope

Status: draft for owner approval · Date: 2026-12-03

This document is the output of Phase 0, Step 1 (critical analysis). Decisions derived from it are recorded as ADRs in [`docs/decisions/`](../decisions/).

## 1. Development environment (observed, 2026-12-03)

| Item | Observed | Implication |
|---|---|---|
| OS | Linux 6.14 (Ubuntu 24.04 userland) | OK |
| CPU | 16 logical cores | Local Spark `local[*]` and Polars parallelism are viable |
| RAM | 31 GiB total, ~10 GiB available at inspection time | Criteo (≈14M rows × 16 cols) fits in memory as Parquet/Arrow (~1–2 GiB), but pandas copies can multiply that; use Polars/DuckDB for heavy steps |
| GPU | RTX 4060, 8 GiB VRAM, driver 580 | Not needed for MVP. Possibly useful for XGBoost/LightGBM/CatBoost on Criteo (Phase 5) — only if benchmarks show benefit |
| Disk | 915 GB, **86 % used, 123 GB free** | Risk: raw + bronze/silver/gold copies of Criteo + Docker images. Budget ≤ 20 GB for project data; prefer Parquet+zstd; never keep multiple uncompressed CSV copies |
| System Python | 3.9.7 (Anaconda) | Too old. Use `uv` (installed) to manage Python 3.12 per project; do not touch Anaconda |
| uv / poetry | both installed | Choose `uv` (ADR-0002) |
| Node / pnpm | Node 22.18, pnpm 10.9 | Compatible with current Next.js |
| Docker | 29.1 + Compose v2 | Postgres runs in Docker locally (no local `psql`) |
| Java | OpenJDK 21 | Compatible with Spark 4.x for local PySpark |

## 2. Feature classification

### Essential (MVP — Phases 1–2)
- Experiment Design with pre-registration and immutable plan versions.
- Power analysis: two proportions, two means, unequal allocation, multi-arm (Bonferroni-adjusted pairwise), cluster design effect; duration from daily traffic.
- Data ingestion: CSV/Parquet upload + curated public datasets (Marketing A/B, Cookie Cats); column mapping.
- Data quality & validation: missing, duplicates, multi-assignment, invalid arms, SRM (only when expected allocation is declared), balance (SMD) when covariates exist, severity classification (Valid / Warning / Invalid / Insufficient information).
- Frequentist core: two-proportion z, χ², Fisher, Welch t, Mann–Whitney, bootstrap CIs (percentile + BCa), risk difference / RR / OR, Cohen's h / d, absolute and relative lift (with delta-method / Fieller-free log-ratio CI), Holm / BH corrections.
- Basic Simulation Lab: type I error, power, CI coverage, peeking demonstration.
- Experiment tracking in PostgreSQL (runs, seeds, versions, results JSON, audit log).
- Exports: JSON, CSV, Markdown (HTML/PDF later).
- Dashboard + English UI with i18n scaffolding (pt-BR strings added progressively).

### Optional / later phases
- Bayesian (Phase 3), sequential (Phase 3), variance reduction (Phase 3), causal (Phase 4), uplift (Phase 5), Spark/Databricks (Phase 6), AI analyst + PDF reports (Phase 7), SDK & online experimentation (Phase 8).
- Excel/JSON/PostgreSQL/API ingestion: deferred to Phase 3+ (CSV and Parquet cover MVP).
- Repeated-measures power, CUPAC, IV, DiD, uplift trees: only "when applicable"; scheduled late.

### Candidates to cut or simplify (complexity without proportional value)
| Item | Recommendation | Reason |
|---|---|---|
| Separate Python packages per engine (statistical/causal/uplift/simulation/shared) | **One** library `experimentlab` with subpackages + optional extras; layering enforced by `import-linter` | Five packages = five pyproject/versioning surfaces before any code exists. Subpackages give the same separation (ADR-0003) |
| DVC | Not in MVP. Datasets are versioned by **content checksum + manifest** in Postgres; raw files re-downloadable from sources | DVC needs a remote; adds cognitive load. Re-evaluate in Phase 6 |
| Delta Lake locally | Only inside Databricks (Phase 6). Locally: plain Parquet | delta-rs/Spark-Delta adds dependency weight without need locally |
| Great Expectations | Use **Pandera** (pandas + Polars support) | GE is heavy; Pandera schemas are code and testable |
| CausalML + scikit-uplift + EconML all together | EconML (meta-learners, DML, causal forest) + DoWhy (identification/refutation). Qini/AUUC implemented in-house and cross-checked against scikit-uplift in a **test-only** environment. CausalML only if uplift trees are needed, isolated extra | Dependency conflicts (see §5); scikit-uplift maintenance is low |
| Three GBM libraries | LightGBM default; XGBoost as second; CatBoost optional | Avoid redundant estimators; comparison value is marginal |
| Plotly.js **and** ECharts | Pick one (ADR-0006: ECharts) | Bundle size and duplicated chart components |
| OpenTelemetry in MVP | Structured logs (structlog, JSON) + request IDs in MVP; OTel in Phase 9 | OTel collector/back-end is infra overhead for a demo |
| Redis/Celery for async jobs | Postgres-backed job table (`SELECT … FOR UPDATE SKIP LOCKED`) + one worker process | One less service; adequate throughput for a portfolio (ADR-0005) |

## 3. Dependencies between modules

```mermaid
flowchart LR
  SIM[Simulation engine] --> VAL[Statistical validation harness]
  CONTRACTS[Result contracts] --> FREQ[Frequentist tests]
  CONTRACTS --> POWER[Power analysis]
  FREQ --> VAL
  POWER --> VAL
  DQ[Data quality / SRM] --> ANALYSIS[Analysis orchestration]
  FREQ --> ANALYSIS
  DATA[Dataset ingestion + catalog] --> DQ
  ANALYSIS --> TRACK[Experiment tracking]
  DESIGN[Experiment design / pre-registration] --> ANALYSIS
  TRACK --> API[FastAPI] --> WEB[Next.js UI]
  FREQ --> BAYES[Bayesian] & SEQ[Sequential] & VR[Variance reduction]
  VR --> CAUSAL[Causal inference] --> UPLIFT[Uplift modeling]
  UPLIFT --> MLFLOW[MLflow / registry]
  ANALYSIS --> BIZ[Business impact] --> AI[AI analyst] & REPORTS[Reports]
  TRACK --> SDK[Assignment SDK / events]
```

## 4. Risks

### 4.1 Statistical risks
| ID | Risk | Mitigation |
|---|---|---|
| SR-01 | SRM check on a dataset whose intended allocation is unknown (Marketing A/B is ≈96/4 by design) produces false alarms or false reassurance | SRM requires a **declared** expected allocation; if absent → status `insufficient_information`, never `valid` |
| SR-02 | Peeking: users re-running fixed-horizon tests on partial data | Fixed-horizon results on a locked plan flag "analysis before planned sample size" as `exploratory`; Simulation Lab demonstrates inflation; Phase 3 adds always-valid methods |
| SR-03 | Wrong unit of analysis (Fast Food: stores observed over 4 weeks; promotion randomized per store/market) | Data model captures randomization unit vs analysis unit; mismatch → warning and cluster-robust methods required |
| SR-04 | Relative-lift CI computed naively | Use log-ratio delta method for RR CI; bootstrap as cross-check; documented formulas |
| SR-05 | Test selection driven by normality tests | Engine never auto-switches by normality p-value; default is Welch (robust to unequal variances) with bootstrap available; choice is declared in the plan |
| SR-06 | Heavy tails (Cookie Cats `sum_gamerounds` has extreme values) | Report both mean-based (Welch, bootstrap) and rank-based estimands, clearly labelled as different estimands; winsorization only as a pre-registered option |
| SR-07 | Misinterpretation in UI copy (p-value, non-significance) | Interpretation text generated by deterministic templates reviewed against a checklist (docs/statistics/interpretation-rules.md, Phase 1) and tested |
| SR-08 | Multiple metrics/arms without correction | Plan declares correction strategy; secondary metrics labelled; Holm default for confirmatory families |
| SR-09 | Criteo results over-interpreted | Catalog + UI banners: anonymized, sub-sampled, features not interpretable, results don't recover the original campaign incrementality |
| SR-10 | Uplift evaluation leakage (tuning and policy selection on test fold) | Strict train/validation/test split with frozen test set; cross-fitting for nuisance models |
| SR-11 | Monte Carlo tolerances chosen after seeing results | Tolerances fixed in docs/statistics/validation-protocol.md **before** running (see §5 of that doc) |
| SR-12 | ab_data.csv contains mismatched group/page rows and duplicated users | Treated as a **data-quality teaching case**: detection is the feature, not silent cleaning |

### 4.2 Architectural risks
| ID | Risk | Mitigation |
|---|---|---|
| AR-01 | Statistical logic leaking into API/UI | Engine is a pure library with no FastAPI/DB imports; enforced by import-linter contract in CI |
| AR-02 | Result schema churn breaking UI and reports | Versioned Pydantic result contracts (`schema_version`), JSON Schema exported and used to generate TS types |
| AR-03 | Long-running analyses blocking request threads | All analyses > ~1 s run as jobs in a worker process |
| AR-04 | Over-engineered package split | Single library with subpackages (ADR-0003) |
| AR-05 | Reproducibility drift (dependency upgrades change numbers) | `uv.lock` committed; each run stores engine version, git SHA, lock hash, seed |

### 4.3 Infrastructure & cost risks
| ID | Risk | Mitigation |
|---|---|---|
| IR-01 | Free tiers change or sleep (cold starts) | Demo tolerates cold start; documented in README; no paid service without owner approval |
| IR-02 | Public uploads abused (storage, CPU) | Demo mode: curated datasets only + small upload cap (e.g. 20 MB, 200k rows) for authenticated users; per-user quotas; job timeouts |
| IR-03 | Neon free storage (~0.5 GB) exhausted by raw data | Postgres stores **metadata and results only**; datasets in Parquet object storage |
| IR-04 | Databricks Free Edition quotas (serverless only, daily quota shutdown, no commercial use) | Spark pipelines run locally with `local[*]`; Databricks is an optional demonstration target, never a dependency |
| IR-05 | Local disk at 86 % | Data budget, `scripts/clean_data.sh`, compressed Parquet, Docker prune guidance |
| IR-06 | LLM API spend | Provider adapter with hard monthly budget, token tracking; Ollama for local dev |

## 5. Possible incompatibilities (to verify in spikes, not assumed)
- **EconML / CausalML / scikit-uplift vs NumPy 2 / scikit-learn ≥1.5 / Python 3.12**: historically these pinned older versions. Phase 4/5 starts with a dependency spike (T4.0 / T5.0) in an isolated extra; core engine must never be constrained by them.
- **PyMC** pulls PyTensor (C compilation); install time and BLAS configuration. Isolated in `bayes` extra.
- **PySpark 4.x** requires Java 17/21 — Java 21 present. Spark brings ~400 MB; isolated in `spark` extra / separate env.
- **Pandera + Polars** support is newer; pin and test.

## 6. Simplification opportunities (summary)
1. One Python library, optional extras per heavy domain.
2. Postgres as metadata store **and** job queue; no Redis/Celery.
3. Parquet + DuckDB for analytical reads in the API; Spark only for the Criteo pipeline.
4. Deterministic, template-based interpretations in MVP; LLM only in Phase 7, layered on top.
5. Curated public datasets processed offline; the public demo serves precomputed gold tables plus light on-demand analyses.
6. MLflow introduced only when models exist (Phase 5), with local file/SQLite backend.

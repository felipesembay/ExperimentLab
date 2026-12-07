# ExperimentLab

**End-to-end A/B testing and causal inference platform** — design experiments, check whether they are valid, analyse them with frequentist, Bayesian and sequential methods, estimate causal and heterogeneous effects, and turn the results into business decisions you can defend.

> **Status: Phase 1 validated; Phase 2 API, persistence, queue/worker, local/S3 storage, authentication, upload/mapping, power endpoints, analysis jobs, experiment/decision lifecycle and history/replay/exports, web scaffold, design system, charts and data/designer/power/quality/analysis/simulation/history/documentation/settings pages, local Compose and container E2E/CI integration and public Free deployment and curated examples implemented (T2.1–T2.21).** See [PROJECT_STATE.md](PROJECT_STATE.md). Phase 3 has started: [detailed plan](docs/planning/phase3.md), with omnibus ANOVA/Welch/Kruskal–Wallis implemented and validated in the core engine (T3.1); web integration follows later tasks.

## Public demo

[Open ExperimentLab](https://experimentlab-six.vercel.app) — English and pt-BR.
Vercel Hobby + Render Free + Neon Free; free services can sleep or pause at quotas.
Public sign-up/uploads are closed; prospective power calculations and authored
method documentation are available. The catalog includes licensed Marketing A/B data and saved synthetic teaching
examples (T2.21). Deployment/security/budget details: [deployment runbook](docs/architecture/deployment.md).

For local platform tests, [generate the three synthetic dataframes](docs/datasets/synthetic-testing.md)
(binary conversions, continuous revenue and deliberate quality defects; CSV/Parquet).

## Why
Most A/B testing tools stop at a p-value. ExperimentLab is built around **statistical correctness first**:
- pre-registered, versioned experiment plans;
- validity checks (sample ratio mismatch, balance, assignment integrity) before any conclusion;
- each method validated against SciPy/statsmodels and by Monte Carlo simulation with acceptance criteria set in advance;
- interpretations that keep statistical and practical significance apart;
- full reproducibility (seed, data checksum, code version, dependency lock).

## Planned capabilities (by phase)
| Phase | Capability |
|---|---|
| 1 | Statistical engine: power analysis, proportion & mean tests, bootstrap, multiplicity, data quality/SRM, simulation |
| 2 | Web MVP: experiment designer, power UI, uploads, quality report, frequentist analysis, history, exports |
| 3 | A/B/n, Bayesian, sequential testing, variance reduction (CUPED) |
| 4 | Causal inference (IPW, AIPW, DML) with diagnostics |
| 5 | Uplift modelling (meta-learners, causal forests, Qini/AUUC) + MLflow |
| 6 | Data engineering at scale (Criteo, 14M rows): pandas vs Polars vs DuckDB vs PySpark, Databricks |
| 7 | Business impact, reports, AI experiment analyst |
| 8 | Assignment SDK, feature flags, event ingestion |

Full plan: [ROADMAP.md](ROADMAP.md).

## Architecture (target)
Next.js frontend (Vercel) → FastAPI API + worker (container) → PostgreSQL (metadata, runs, audit) + Parquet object storage (datasets). Statistical engine is a pure Python library (`experimentlab`) with no web/DB dependencies. Details: [docs/architecture/overview.md](docs/architecture/overview.md).

## Stack
Python 3.12 (uv) · NumPy · SciPy · statsmodels · pandas/Polars/DuckDB · Pydantic · FastAPI · SQLAlchemy/Alembic · PostgreSQL · Next.js/TypeScript/Tailwind/shadcn/ui · Apache ECharts · TanStack Query · next-intl · Docker · GitHub Actions. Later phases: PyMC/ArviZ, EconML/DoWhy, LightGBM/XGBoost, MLflow, Optuna, PySpark/Databricks.

## Run the local web workspace (Docker Compose)

```bash
python3 scripts/compose_setup.py
export EXPERIMENTLAB_GIT_SHA="$(git rev-parse HEAD)"
docker compose up --build --wait
```

Open [localhost:8080](http://localhost:8080) and create a local account. Requires
Docker/Compose v2; use `docker-compose` if installed as the standalone v2 CLI.
API/worker/web run from locked images; PostgreSQL and uploaded objects persist in
named volumes. `docker compose down` stops the workspace and preserves data.
Secrets are generated locally outside Git. No cloud account or public deployment.
Container tests and details: [Compose operation](docs/architecture/compose.md).

## Curated demonstration results (exploratory)

The CC0 Marketing A/B source and a reproducible100,000-row sample are available in
the public catalog, with immutable mappings/checksums. The sample uses PCG64 seed
20261207 without replacement, retaining source row order. It contains real source
observations; it is not synthetic. Full-source analyses exceed the public demo's
100k-row computation cap, so the full artifact is available for catalog/preview.

| Artifact | Rows | PSA conversion | Ad conversion | Ad − PSA | 95% Newcombe CI | Pooled z-test p-value |
|---|---|---|---|---|---|---|
| marketing-full | 588,101 | 1.785% | 2.555% | 5.3003 pp | [0.5873, 0.9360] pp | 1.7053e-13 |
| marketing-sample | 100,000 | 1.734% | 2.568% | 5.7739 pp | [0.3722, 1.2071] pp | 0.00096046 |

The intended allocation/randomization evidence is undocumented: SRM and overall
quality are `insufficient_information`, not a validated randomization claim. No
observed split is substituted for the designed allocation. Exposure fields are
post-treatment and excluded from covariate adjustment. These retrospective
comparisons do not establish a causal release decision or financial impact.
Reproduce with `uv run python scripts/curated_results.py`; complete result
contracts: [verified aggregate report](docs/reports/validation/curated-demo-2026-12-07.json).

The read-only Overview also offers saved, explicitly **synthetic** worker reports
from a dedicated non-login workspace. They are educational examples, not real
experimental evidence. Cookie Cats/ab_data raw data are not redistributed because
their license permission remains unconfirmed. See [curation operation](docs/architecture/curation.md).

## Datasets
Marketing A/B, Cookie Cats, landing page (`ab_data.csv`), Fast Food campaign, Hillstrom e-mail, Criteo Uplift v2.1. Sources, licenses and limitations: [docs/datasets/catalog.md](docs/datasets/catalog.md). Raw data is never committed.

## Getting started (engine)
Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is provisioned by uv.

```bash
uv sync                                   # create env, install engine + dev tools
# Tests now also require TEST_DATABASE_URL on a disposable PostgreSQL 16 cluster:
# setup: docs/architecture/database.md
make check                                # lint, types, import contracts, tests + coverage, fast Monte Carlo
uv run pytest -m mc                       # full Monte Carlo validation (~3 min, 8 workers)

# public datasets (downloaded from source, never committed)
uv run --group pipelines python pipelines/ingestion/ingest_public.py marketing_ab
uv run --group pipelines python pipelines/ingestion/ingest_public.py cookie_cats
uv run --group notebooks python scripts/run_notebooks.py
```

```python
from experimentlab.power import sample_size_two_proportions
from experimentlab.stats import BinaryArm, two_proportion_ztest
from experimentlab.interpretation import interpret

plan = sample_size_two_proportions(baseline=0.10, mde=0.02)  # n per arm = 3,841
res = two_proportion_ztest(
    BinaryArm("control", 1200, 10_000),
    BinaryArm("treatment", 1320, 10_000),
    practical_threshold=0.005,
)
print(interpret(res, locale="pt-BR").interpretation.statistical)
```

## Getting started (API)

```bash
uv sync --frozen
make api                                  # http://127.0.0.1:8000/api/v1/docs
# Configure TEST_DATABASE_URL as documented in docs/architecture/database.md first.
make test-api                             # API + real PostgreSQL tests, coverage ≥ 80 %
make test-db                              # migrations, constraints, roles and triggers
```

Health and version: `/api/v1/health`, `/api/v1/version`. Configuration and error/log
contracts: [apps/api/README.md](apps/api/README.md). PostgreSQL setup and migrations:
[database.md](docs/architecture/database.md). Repository ownership rules: [repositories.md](docs/architecture/repositories.md). Queue/worker: [jobs.md](docs/architecture/jobs.md) (`make worker`). Object storage: [storage.md](docs/architecture/storage.md). Authentication, statistical handlers, frontend and full app
(`docker compose up`) remain scheduled for later Phase 2 tasks.

## Validation
Every method is checked against SciPy/statsmodels and by Monte Carlo simulation, with acceptance criteria fixed in advance ([protocol](docs/statistics/validation-protocol.md), [latest report](docs/reports/validation/)). Failures are recorded, not hidden: e.g. the BCa bootstrap under-covers for skewed means at n = 200 per arm (≈ 92.5 % for a nominal 95 %), so Welch's interval is the default and the bootstrap warns in that regime.

## Documentation map
| File | Purpose |
|---|---|
| [PROJECT_SPEC.md](PROJECT_SPEC.md) | Requirements, contracts, acceptance criteria |
| [ROADMAP.md](ROADMAP.md) / [TASKS.md](TASKS.md) | Phases, backlog |
| [PROJECT_STATE.md](PROJECT_STATE.md) / [HANDOFF.md](HANDOFF.md) | Current state, agent handoff |
| [AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md) | Instructions for AI agents |
| [docs/statistics/](docs/statistics/) | Method specifications & validation protocol |
| [docs/decisions/](docs/decisions/) | Architecture Decision Records |

## Limitations
Public datasets have limited documentation of their randomization procedures; results on them are illustrative and are labelled as such. Synthetic data is always labelled synthetic.

## License
Code: [MIT](LICENSE). Datasets are **not** covered by this license and are not distributed in this repository; each has its own terms (see the [catalog](docs/datasets/catalog.md)). Cookie Cats has no stated license, so only aggregate results derived from it are published here.

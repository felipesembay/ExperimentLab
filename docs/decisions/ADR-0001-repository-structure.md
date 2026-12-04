# ADR-0001 — Monorepo structure

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
The initial brief proposes 6 Python packages, 4 pipeline folders, 8 notebook folders and a medallion `data/` tree up front. Most would be empty until Phases 3–8. Empty scaffolding misleads other agents into thinking code exists, and multiplies config surfaces.

## Options
1. Create the full proposed tree now.
2. Monorepo, but create folders only when the phase that fills them starts.

## Decision
Option 2. Target layout (folders appear when their phase starts; phase in brackets):

```text
ExperimentLab/
├── apps/
│   ├── api/                  # FastAPI app + worker entrypoint            [P2]
│   └── web/                  # Next.js frontend                           [P2]
├── packages/
│   ├── core/                 # Python lib `experimentlab`                  [P1]
│   │   ├── src/experimentlab/{contracts,stats,power,quality,simulation,interpretation,datasets}/
│   │   │   # later: bayes/ [P3], sequential/ [P3], variance/ [P3], causal/ [P4], uplift/ [P5], business/ [P7]
│   │   └── tests/{unit,reference,montecarlo}/
│   ├── sdk-python/           #                                            [P8]
│   └── sdk-js/               #                                            [P8]
├── pipelines/                # batch jobs: ingestion [P1], medallion/spark [P6], training [P5]
├── notebooks/                # narrative analyses, numbered per dataset    [P1+]
├── configs/datasets/         # dataset manifests (YAML)                   [P0]
├── data/                     # gitignored: bronze/ silver/ gold/ synthetic/
├── scripts/                  # dev utilities
├── docs/{architecture,statistics,datasets,decisions,planning,reports}/
├── .github/workflows/        #                                            [P1]
├── docker-compose.yml        #                                            [P2]
└── pyproject.toml            # uv workspace root                          [P1]
```

Differences from the brief: `apps/frontend`→`apps/web`, `apps/backend`→`apps/api` (conventional names); one engine package instead of five (ADR-0003); `tests/` live beside each package; `experiments/` and `artifacts/` removed (experiments live in Postgres, artifacts in object storage/MLflow).

## Consequences
+ Repository always reflects real state. + Fewer config files. − Folder creation is part of each phase's first task.

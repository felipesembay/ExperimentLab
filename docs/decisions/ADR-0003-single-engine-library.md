# ADR-0003 — Single engine library with subpackages and optional extras

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Brief proposes `statistical_engine`, `causal_engine`, `uplift_engine`, `simulation_engine`, `shared` as separate packages. They share result contracts and utilities, and are released together.

## Options
1. Five installable packages.
2. **One package `experimentlab` with subpackages; heavy dependencies as extras** (`[bayes]` PyMC/ArviZ, `[causal]` EconML/DoWhy, `[uplift]` LightGBM/XGBoost(+CatBoost), `[spark]` PySpark, `[mlflow]`).

## Decision
Option 2. Layering is enforced by `import-linter` contracts, e.g.:
- `contracts` imports nothing internal.
- `stats`, `power`, `quality` import only `contracts` and `_utils`.
- `simulation` may import `stats` (to run Monte Carlo).
- No subpackage imports `fastapi`, `sqlalchemy`, or any `experimentlab_api` module.
- Heavy extras are imported lazily inside their subpackage only.

## Consequences
+ One version, one changelog, simple imports. + Core install stays light (numpy, scipy, pandas, statsmodels, pydantic). − Discipline required to keep extras isolated (enforced in CI by installing core-only and importing all core modules).

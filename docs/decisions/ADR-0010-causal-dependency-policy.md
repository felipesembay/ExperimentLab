# ADR-0010 — Dependency policy for causal and uplift libraries

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Brief lists EconML, DoWhy, CausalML, scikit-uplift, XGBoost, LightGBM, CatBoost. These overlap and have historically pinned older NumPy/scikit-learn versions.

## Decision
- **EconML**: meta-learners (S/T/X/DR), DML, CausalForestDML — primary causal ML library.
- **DoWhy**: causal graph, identification, refuters (placebo, random common cause, data subset) — used for observational analyses and robustness.
- **Qini / AUUC / uplift@k**: implemented in-house (small, well-defined), validated against scikit-uplift and/or CausalML **in a test-only dependency group** so production deps are unaffected.
- **CausalML**: only if uplift trees / uplift random forest are required (Phase 5), in isolated extra; dropped if incompatible.
- **Base learners**: scikit-learn (logistic, RF), LightGBM (default GBM), XGBoost (comparison). CatBoost optional, only if it adds measurable value.
- **Hyperparameter optimization**: Optuna (TPE) — "Bayesian optimization" in practice; justified in Phase 5.
- Each phase starts with a dependency spike (T4.0, T5.0) producing a compatibility matrix committed to docs; no library is added without passing it.

## Consequences
+ Core never blocked by causal libs. − Some metric code we own; mitigated by cross-library tests.

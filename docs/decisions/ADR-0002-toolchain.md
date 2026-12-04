# ADR-0002 — Toolchain: Python 3.12 + uv, Node 22 + pnpm

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
System Python is 3.9 (Anaconda) — too old. `uv` and `poetry` are installed. Node 22.18 and pnpm 10.9 are installed. Scientific stack (PyMC, EconML, PySpark) lags behind the newest Python releases.

## Options
- Python 3.13: newest, but causal/uplift libraries historically lag one or two minors.
- **Python 3.12**: mature support across NumPy 2, SciPy, statsmodels, PyMC, PySpark 4; widest compatibility for EconML/DoWhy (to verify in spikes T4.0/T5.0).
- Package managers: poetry vs **uv** (workspace support, lockfile, very fast, manages Python versions without touching Anaconda).

## Decision
Python **3.12** pinned via `.python-version`, `uv` workspace with committed `uv.lock`. Node **22 LTS** + **pnpm** for the web app. Lint/format: ruff; types: mypy (strict on `experimentlab`). Frontend: eslint + prettier + tsc.

## Consequences
+ Reproducible environments; fast CI. − Contributors need `uv` (one-line install). Revisit 3.13 at Phase 9.

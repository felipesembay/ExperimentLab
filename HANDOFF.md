# Handoff

Last update: 2026-12-04 · Agent: Claude Code (Opus 5.5)

## Last task executed
Phase 1 — Statistical engine, tasks T1.1–T1.15 and T1.20 (reference verification); MIT license; first commit to public repo.

## Changes made
- `pyproject.toml` (uv workspace root, ruff/mypy/pytest/coverage config, dependency groups `dev`, `pipelines`, `notebooks`), `.python-version`, `uv.lock`, `.importlinter`, `Makefile`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`.
- `packages/core/` — library `experimentlab`: `contracts/`, `power/`, `stats/`, `quality/`, `simulation/`, `interpretation/`, `datasets/`; tests in `packages/core/tests/{unit,reference,montecarlo}`.
- `pipelines/ingestion/ingest_public.py`, `scripts/{export_schemas,run_notebooks,validation_report}.py`.
- `notebooks/_common.py`, `01_marketing_ab.(py|ipynb)`, `02_cookie_cats.(py|ipynb)`.
- `configs/datasets/marketing_ab.yaml`, `cookie_cats.yaml` (source, license, checksums), `*.ingested.json` (provenance).
- `docs/references.md` rewritten with verified bibliographic data (DOIs/ISBNs) and R24–R31 (Wilson, Welch, Woolf, Haldane, Hedges, Mann–Whitney, Hodges–Lehmann, DiCiccio–Efron).
- `LICENSE` (MIT, root and `packages/core/`), `packages/core/pyproject.toml` license field, README license section, `.gitignore` (+ `.import_linter_cache/`).
- Docs: statistics specs (implementation sections), validation-protocol §5 (recorded failures + amendments), catalog, ADR statuses → Accepted, PROJECT_SPEC (new practical category), schemas, validation report.

## Decisions taken
- Added practical-significance category `significant_practical_uncertain` (a test showed "inconclusive" would contradict a significant result). Spec updated.
- `mc_standard_error` optional in `MonteCarloEstimate` (RMSE has no simple MC SE).
- Monte Carlo workers use `forkserver` (fork in multi-threaded parent can deadlock).
- Silver layer never removes rows; quality module reports issues.
- Interpretation: "is likely" removed from frequentist business text (quasi-Bayesian wording).
- Cookie Cats (license Unknown): local only, notebooks print aggregates only.
- Bootstrap warns for |skewness| > 1 with < 1,000 units/arm (from validation evidence).
- Owner decisions 2026-12-04: code license MIT; public repo https://github.com/felipesembay/ExperimentLab; time budget ≥ 4 h/week; T1.20 authorized.
- Unverified subtitles were dropped from references rather than guessed.

## Commands executed (key)
- `uv python install 3.12`, `uv sync`, `uv add …` (pyarrow, kagglehub, jupytext, nbclient, ipykernel, types-PyYAML).
- `uv run --group pipelines python pipelines/ingestion/ingest_public.py marketing_ab|cookie_cats` (anonymous kagglehub download).
- `uv run --group notebooks python scripts/run_notebooks.py`.
- `uv run python scripts/validation_report.py`.
- Reference checks: Crossref REST API, arXiv API, OpenAlex, Open Library, HTTP fetch (no credentials, generic user agent).
- `git remote add origin https://github.com/felipesembay/ExperimentLab.git`, first commit, `git push -u origin main`.

## Test results
- `uv run pytest -m "not mc" --cov --cov-fail-under=95` → 158 passed, 98.78 %.
- `uv run pytest -m mc` → 18 passed in 193 s.
- `make lint typecheck imports` → clean.
- 2026-12-04 `make check` → all green (158 passed, 99 % coverage; 9 fast MC passed).

## Errors found
- Bootstrap BCa under-coverage at n = 200 skewed (validation failure, documented, not hidden).
- Flawed rare-event test design (fixed, documented).
- SciPy `nct.cdf` returns NaN in extreme tails (guarded).
- Editable install built before sources existed (fixed with `uv sync --reinstall-package experimentlab`).

## Pending
- CI has not run on GitHub yet — check the first Actions run after push.
- Fast Food dataset license ("Other, specified in description") to read before Phase 3.

## Next steps
1. M1 review with owner.
2. Phase 2 starts with T2.1 (API skeleton) and T2.2 (DB schema) after approval.

# Project State

Last update: 2026-12-04 · Current phase: **1 — Statistical engine complete (16/16); M1 awaiting owner review before Phase 2**

## Summary
Phase 0 plan approved by the owner on 2026-12-03 (all ADRs Accepted). The `experimentlab` core library is implemented and validated: contracts, power analysis, binary and continuous tests, resampling, multiplicity, data quality/SRM, simulation/Monte Carlo, deterministic EN/pt-BR interpretations, dataset catalog/ingestion. Two public datasets ingested and analysed in notebooks. No web app yet (Phase 2). Code license MIT (owner decision 2026-12-04). Public GitHub repo: https://github.com/felipesembay/ExperimentLab. Owner time budget: at least 4 h/week.

## Completed (Phase 1)
| Task | Deliverable |
|---|---|
| T1.1 | uv workspace (Python 3.12.13), ruff, mypy strict, pytest/hypothesis, import-linter, Makefile, pre-commit, CI workflow file (not pushed) |
| T1.2 | Pydantic contracts + JSON Schemas in `docs/architecture/schemas/` |
| T1.3 | Power: proportions, means (noncentral t), multi-arm, cluster DEFF, duration, curves |
| T1.4 | z-test (Wald/Newcombe), Fisher, χ², logistic regression, RR/OR, Cohen's h |
| T1.5 | Welch/Student t, Hedges' g, delta-method relative lift, Mann–Whitney + Hodges–Lehmann |
| T1.6 | Bootstrap (BCa/percentile), permutation test |
| T1.7 | Bonferroni, Holm, BH |
| T1.8 | Synthetic generators, reproducible parallel Monte Carlo (forkserver), scenarios (peeking, clustering) |
| T1.9 | Data quality DQ-01…DQ-12, overall status rule |
| T1.10 | Interpretation templates EN + pt-BR with forbidden-phrase tests |
| T1.11 | MC validation suite + report `docs/reports/validation/mc-validation-2026-12-04.md` |
| T1.12–13 | Manifests, checksums, bronze→silver pipeline; Marketing A/B and Cookie Cats ingested |
| T1.14 | Notebooks `notebooks/01_marketing_ab.(py|ipynb)`, `02_cookie_cats.(py|ipynb)` |
| T1.15 | Method docs updated with implementation and validation notes |
| T1.20 | References R01–R22 verified (DOI/ISBN/URL), R24–R31 added — `docs/references.md` |

## In progress / pending
- None in Phase 1. Owner review of M1 pending.

## Results obtained (real data, exploratory — no pre-registered plans)
- Marketing A/B: conversion psa 1.79 % (n = 23,524) vs ad 2.55 % (n = 564,577); difference +0.77 pp (95 % Newcombe CI +0.59 to +0.94 pp), p < 0.0001; relative lift +43 % (CI +30 % to +58 %). Quality: insufficient_information (allocation undocumented).
- Cookie Cats: 1-day retention 44.82 % vs 44.23 % (p = 0.074, Holm 0.074); 7-day retention 19.02 % vs 18.20 %, −0.82 pp (95 % CI −1.33 to −0.31 pp), p = 0.0016 (Holm 0.0031); sum_gamerounds Welch difference −1.16 rounds (95 % CI −3.72 to +1.40), p = 0.38. Quality: insufficient_information.

## Tests executed (2026-12-03)
- `uv run pytest -m "not mc" --cov` → 158 passed, coverage 98.78 %.
- `uv run pytest -m mc` → 18 passed (193 s, 8 workers).
- `ruff check`, `ruff format --check`, `mypy` (strict, 42 files), `lint-imports` (3 contracts kept) → clean.

## Known issues / findings
- **Validation failure recorded**: bootstrap BCa coverage for a skewed mean difference at n = 200/arm = 0.924–0.927 (< pre-registered 0.93). Passes at n = 1,000 (0.937). Bootstrap now warns for |skew| > 1 and n < 1,000. Welch remains the default.
- Original rare-event Wald test design was flawed (degenerate intervals); replaced, documented in validation-protocol §5.
- Cookie Cats license is **Unknown** → local use only; publish aggregates only.
- R20 (Holm 1979) has no DOI; issue number not confirmed (JSTOR blocks automated checks). R04 online edition is revised periodically.
- Notebook kernels run over local TCP (nbclient default); acceptable locally.
- Local disk ~86 % full; project data currently 52 MB.

## Next recommended task
1. Owner review of Phase 1 (M1) → approval to start Phase 2 (T2.1 API skeleton + DB).
2. At 4 h/week Phase 2 (≈179 h estimated) takes roughly 45 weeks; consider trimming MVP scope with the owner.

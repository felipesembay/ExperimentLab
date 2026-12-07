# experimentlab (core engine)

Pure-Python statistical engine of ExperimentLab. No web or database dependencies (enforced by import-linter).
Specs: `docs/statistics/`. Run tests from repo root: `uv run pytest`.

Multi-arm omnibus inference (Phase3 engine API):

```python
from experimentlab.stats import one_way_anova, kruskal_wallis

# Illustrative synthetic values, not experimental evidence.
groups = {"control": [1, 2, 3, 4, 5], "variant_b": [2, 4, 5, 7, 8], "variant_c": [1, 3, 5, 7, 9]}
welch = one_way_anova(groups)  # Explicit default: unequal variances permitted
classical = one_way_anova(groups, equal_variances=True)
ranks = kruskal_wallis(groups)  # Different estimand; not a test of means
```

These AnalysisResult objects retain assumptions, missing counts and provenance.
A global rejection does not identify a winning arm or supply a pairwise effect.
Use an explicit method chosen before outcomes; there is no automatic normality or
variance pre-test. Post-hoc families and web/API integration are later tasks.
See `docs/statistics/multi-arm.md` for degenerate inputs and validation regimes.

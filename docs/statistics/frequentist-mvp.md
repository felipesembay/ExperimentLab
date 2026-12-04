# Frequentist Methods — MVP Specification

All methods return `AnalysisResult` (PROJECT_SPEC §6.4). Reference implementations for cross-checks are listed per method.

## Binary metrics
| Method | Statistic / CI | Assumptions | Reference impl. |
|---|---|---|---|
| Two-proportion z-test | z with pooled SE under H₀; CI for Δ: Wald unpooled (default) and Newcombe hybrid score (recommended when p near 0/1) | independent units, randomization, large counts (n·p ≥ 10 rule of thumb, reported as diagnostic) | `statsmodels.stats.proportion.proportions_ztest`, `confint_proportions_2indep` |
| χ² test of independence (2×k) | Pearson χ², no continuity correction by default (Yates optional) | expected counts ≥ 5 | `scipy.stats.chi2_contingency` |
| Fisher's exact | conditional exact p; OR CI (conditional MLE) | fixed margins | `scipy.stats.fisher_exact`, `statsmodels Table2x2` |
| Logistic regression | Wald z for treatment coef; OR = exp(β); optional robust (HC) SE | correct link for OR estimand; note: OR ≠ RR; adjusted OR is a conditional estimand | `statsmodels.Logit` |
| Risk difference / RR / OR | RR CI via log delta method: SE(log RR) = √((1−p_T)/x_T + (1−p_C)/x_C) | x_j > 0 | `statsmodels Table2x2` |
| Cohen's h | 2·asin√p_T − 2·asin√p_C | — | closed form |

Relative lift CI = RR CI − 1.

## Continuous metrics
| Method | Notes | Reference |
|---|---|---|
| Welch t (default) | Satterthwaite df; robust to unequal variances; CLT for skewed data needs large n — diagnostic reports skewness and n | `scipy.stats.ttest_ind(equal_var=False)` |
| Student t | only when equal variances justified a priori | `scipy.stats.ttest_ind` |
| Mann–Whitney U | tests stochastic dominance / P(Y_T > Y_C); **not** a test of medians or means; effect size: rank-biserial / common-language effect; Hodges–Lehmann shift with CI (assumes location shift) | `scipy.stats.mannwhitneyu` |
| Paired t / Wilcoxon signed-rank | only for genuinely paired designs (Phase 3 use cases) | scipy |
| Permutation test | difference in means; Monte Carlo permutations B (default 10,000) with seed; p = (1 + #{|T*| ≥ |T|})/(B + 1) | `scipy.stats.permutation_test` |
| Bootstrap CI | percentile and BCa; B default 10,000; seed recorded; stratified by arm | `scipy.stats.bootstrap` |
| Cohen's d / Hedges' g | pooled SD; g with small-sample correction | closed form |

## Multiple comparisons
Bonferroni, Holm (FWER), Benjamini–Hochberg (FDR, assumes independence or PRDS). Applied within a declared family (primary metric across arms; secondary metrics family separately). Reference: `statsmodels.stats.multitest.multipletests`.

## Practical significance classification (FR-FREQ-04)
Given threshold δ (MDE from plan) and CI [L, U] for Δ (direction-adjusted):
- `significant_and_practical`: CI excludes 0 and L ≥ δ (or U ≤ −δ for harm).
- `significant_not_practical`: CI excludes 0 but |Δ̂| < δ.
- `significant_practical_uncertain`: CI excludes 0, |Δ̂| ≥ δ, but the CI still contains effects smaller than δ (added in T1.4 after a test exposed this gap; labelling it "inconclusive" would contradict the significant result).
- `no_practical_effect_supported`: CI within (−δ, δ) (equivalence-style reading; formal TOST in Phase 3).
- `inconclusive`: otherwise.
Note: the second case uses the point estimate; wording states the uncertainty explicitly.

## Explicit non-features
No automatic test selection from Shapiro–Wilk/Levene results. No "observed power". No one-sided test unless pre-registered.

## Implementation & validation (T1.4–T1.7, 2026-12-03)
| Method | Code | Reference test | MC validation |
|---|---|---|---|
| z-test, Wald/Newcombe CI, RR/OR, Cohen's h | `stats/proportions.py` | vs statsmodels `proportions_ztest`, `confint_proportions_2indep`, `Table2x2` (rtol 1e-10) | type I, coverage (R = 4k/20k), power |
| Fisher exact (conditional OR, exact CI) | `stats/proportions.py` | vs `scipy.stats.fisher_exact`, `contingency.odds_ratio` | — |
| χ² independence (2×k) + Cramér's V | `stats/proportions.py` | vs `scipy.stats.chi2_contingency` | — |
| Logistic regression (HC1 default) | `stats/logistic.py` | vs `statsmodels.Logit` | — |
| Welch / Student t, Hedges' g, delta-method relative lift | `stats/means.py` | vs `scipy.stats.ttest_ind` incl. CI (rtol 1e-10) | Welch type I/coverage under heteroscedasticity; Student documented failure (type I 0.24) |
| Mann–Whitney, rank-biserial, Hodges–Lehmann | `stats/nonparametric.py` | vs `scipy.stats.mannwhitneyu` | type I on lognormal data |
| Bootstrap (BCa/percentile), permutation | `stats/resampling.py` | vs `scipy.stats.bootstrap` / `permutation_test`, same seed | BCa under-covers at n = 200 skewed (0.927); OK at n = 1,000 (0.937) — see validation-protocol §5 |
| Bonferroni / Holm / BH | `stats/multiple_testing.py` | vs `statsmodels multipletests` (exact) | Holm FWER with 3 arms |

Implementation notes:
- Mann–Whitney's Hodges–Lehmann CI is skipped above 25M pairwise differences (memory guard); the test itself is unaffected.
- The bootstrap emits a warning for |skewness| > 1 with < 1,000 units per arm, based on the recorded validation failure.
- Practical-significance category `significant_practical_uncertain` was added (see classification above).


## HTTP/worker orchestration (T2.9)

[Analysis runs](../architecture/analysis-runs.md) execute explicit engine methods
after quality, retaining AnalysisResult and recorded inputs/build/seed. Declared
primary/secondary/guardrail families use existing correction methods; raw and
adjusted p-values are kept separate in data and deterministic interpretation.
Pointwise intervals do not imply simultaneous practical claims. Unsupported/
non-estimable metrics are reported as unavailable rather than invented results.
No numerical method or acceptance tolerance changed. Full decision policy remains
T2.10, with T2.9 already blocking invalid/non-confirmatory ship references.

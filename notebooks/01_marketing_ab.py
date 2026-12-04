# %% [markdown]
# # Marketing A/B Testing — ads vs public service announcements
#
# **Dataset:** Marketing A/B Testing (Kaggle, `faviovaz/marketing-ab-testing`, CC0). See
# `docs/datasets/catalog.md` for provenance and limitations.
#
# **Status of this analysis: exploratory.** There is no pre-registered plan for this
# public dataset: the hypothesis, metric and test below were chosen after the data were
# published. Results are illustrative of the engine, not a confirmatory finding.
#
# **Question:** did users who saw ads (`ad`) convert at a different rate from users who saw
# a public service announcement (`psa`, control)?

# %%
from _common import load_silver, manifest, show

from experimentlab.contracts import MetricType
from experimentlab.interpretation import interpret
from experimentlab.quality import OutcomeSpec, QualityConfig, run_quality_checks
from experimentlab.stats import (
    binary_counts,
    chi_square_test,
    logistic_regression,
    two_proportion_ztest,
)

df, prov = load_silver("marketing_ab")
m = manifest("marketing_ab")
print(
    f"rows={len(df):,}  silver sha256={prov['silver']['sha256'][:12]}…  license={prov['license']}"
)
print("columns:", list(df.columns))

# %% [markdown]
# ## 1. Data quality first
#
# The intended allocation is **not documented**, so the expected ratio is not declared and the
# SRM check must report *insufficient information* (BR-04). `total_ads`, `most_ads_day` and
# `most_ads_hour` describe exposure during the campaign — they are **post-treatment** and are
# not used as covariates.

# %%
cfg = QualityConfig(
    treatment="test_group",
    arms=("psa", "ad"),
    control="psa",
    user_id="user_id",
    outcomes=(OutcomeSpec("converted", MetricType.BINARY),),
    randomization_unit="user",
    analysis_unit="user",
)
quality = run_quality_checks(df, cfg)
print("overall:", quality.overall_status.value)
for c in quality.checks:
    print(f"{c.id} {c.status.value:<7} {c.severity.value:<8} {c.message}")

# %%
print("arm shares:", (df["test_group"].value_counts(normalize=True)).round(4).to_dict())

# %% [markdown]
# The split is roughly 96 % / 4 %. Without the designed ratio we cannot tell whether this is
# the intended allocation or a sample ratio mismatch.

# %% [markdown]
# ## 2. Two-proportion comparison
#
# Newcombe's hybrid score interval is used for the difference because the control arm has a
# low conversion rate; the z-test p-value uses the pooled standard error under H0.

# %%
control, treatment = binary_counts(df["converted"], df["test_group"], "psa", "ad")
z = interpret(
    two_proportion_ztest(control, treatment, ci_method="newcombe"),
    quality=quality,
    exploratory=True,
)
show(z)
print("\nrelative risk :", z.extra["relative_risk"], z.extra["relative_risk_ci"])
print("odds ratio    :", z.extra["odds_ratio"], z.extra["odds_ratio_ci"])

# %% [markdown]
# ## 3. Cross-checks with other methods (same estimand family)
#
# χ² (without continuity correction) is equivalent to the two-sided pooled z-test for a 2×2
# table (χ² = z²); logistic regression gives the odds ratio with robust (HC1) standard errors.

# %%
chi = chi_square_test((control, treatment))
print(f"chi2 = {chi.statistic.value:.3f}  vs  z^2 = {z.statistic.value**2:.3f}")
treated = (df["test_group"] == "ad").astype(int)
lr = logistic_regression(df["converted"], treated)
print(
    f"logistic OR = {lr.effect_size.value:.4f}  CI {lr.confidence_interval.lower:.4f}–{lr.confidence_interval.upper:.4f}"
)

# %% [markdown]
# ## 4. Limitations
#
# - Exploratory analysis; no pre-registered plan, MDE or practical threshold (business relevance not assessed).
# - Allocation undocumented: SRM cannot be assessed; randomization procedure unknown.
# - No revenue or cost data: any financial impact would require explicit, user-supplied assumptions.
# - `converted` definition and attribution window are not documented by the source.

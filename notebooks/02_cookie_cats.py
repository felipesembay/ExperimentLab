# %% [markdown]
# # Cookie Cats — moving the first gate from level 30 to level 40
#
# **Dataset:** Mobile Games A/B Testing (Kaggle, `yufengsui/mobile-games-ab-testing`).
# **License: unknown** → used for local analysis only; this notebook prints aggregates, never raw rows.
#
# **Status: exploratory** (no pre-registered plan). Metrics examined: 1-day retention,
# 7-day retention (a family of two, Holm-corrected) and total game rounds (`sum_gamerounds`).

# %%
from _common import load_silver, show

from experimentlab.contracts import MetricType
from experimentlab.interpretation import interpret
from experimentlab.quality import (
    OutcomeSpec,
    QualityConfig,
    run_quality_checks,
    srm_test,
    unit_counts,
)
from experimentlab.stats import (
    adjust_p_values,
    binary_counts,
    bootstrap_ci,
    mann_whitney_test,
    t_test,
    two_proportion_ztest,
)

df, prov = load_silver("cookie_cats")
print(
    f"rows={len(df):,}  silver sha256={prov['silver']['sha256'][:12]}…  license={prov['license']}"
)
print("columns:", list(df.columns))

# %% [markdown]
# ## 1. Data quality

# %%
cfg = QualityConfig(
    treatment="version",
    arms=("gate_30", "gate_40"),
    control="gate_30",
    user_id="userid",
    outcomes=(
        OutcomeSpec("retention_1", MetricType.BINARY),
        OutcomeSpec("retention_7", MetricType.BINARY),
        OutcomeSpec("sum_gamerounds", MetricType.COUNT),
    ),
    randomization_unit="player",
    analysis_unit="player",
)
quality = run_quality_checks(df, cfg)
print("overall:", quality.overall_status.value)
for c in quality.checks:
    print(f"{c.id} {c.status.value:<7} {c.severity.value:<8} {c.message}")
print("\noutlier shares:", next(c for c in quality.checks if c.id == "DQ-08").evidence)
print("sum_gamerounds summary:", df["sum_gamerounds"].describe().round(1).to_dict())

# %% [markdown]
# **SRM sensitivity analysis (assumption, not a fact).** The source does not document the
# intended split. *If* the design was 50/50, the χ² goodness-of-fit test gives:

# %%
counts = unit_counts(df, cfg)
chi2, p = srm_test(counts, {"gate_30": 0.5, "gate_40": 0.5})
print(counts, f"chi2={chi2:.3f} p={p:.4f}  (threshold for 'critical' = 0.001)")

# %% [markdown]
# ## 2. Retention (binary metrics, family of two, Holm correction)

# %%
results = {}
for metric in ("retention_1", "retention_7"):
    c, t = binary_counts(df[metric].astype(float), df["version"], "gate_30", "gate_40")
    results[metric] = interpret(two_proportion_ztest(c, t), quality=quality, exploratory=True)
    print(f"\n=== {metric} ===")
    show(results[metric])

holm = adjust_p_values([results[m].p_value for m in results], "holm", labels=list(results))
print(
    "\nHolm-adjusted:",
    dict(zip(holm.labels, holm.adjusted_p_values, strict=True)),
    "reject:",
    holm.reject,
)

# %% [markdown]
# ## 3. Engagement: `sum_gamerounds` (heavy-tailed count)
#
# Mean-based (Welch, bootstrap) and rank-based (Mann–Whitney) analyses answer **different
# questions**; they are reported side by side, not as alternatives to pick from after the fact.

# %%
y_c = df.loc[df["version"] == "gate_30", "sum_gamerounds"]
y_t = df.loc[df["version"] == "gate_40", "sum_gamerounds"]
welch = interpret(
    t_test(y_c, y_t, control_key="gate_30", treatment_key="gate_40"),
    quality=quality,
    exploratory=True,
    unit="rounds",
)
show(welch)
print()
boot = bootstrap_ci(y_c, y_t, n_resamples=5000, seed=20261203)
print(
    f"bootstrap BCa 95% CI for mean difference: [{boot.confidence_interval.lower:.3f}, {boot.confidence_interval.upper:.3f}]"
)
for w in boot.warnings:
    print("warning:", w)
print()
mw = mann_whitney_test(y_c, y_t)
print(
    f"Mann–Whitney p={mw.p_value:.4f}, rank-biserial={mw.effect_size.value:.4f}, "
    f"P(Y_T > Y_C)+½P(=)={mw.extra['common_language_effect_size']:.4f}"
)
for w in mw.warnings:
    print("warning:", w)

# %% [markdown]
# The BCa interval and Welch's interval for the same mean difference are not identical. Both are
# approximations; with a heavy-tailed metric the resampled means are sensitive to the largest
# values. The largest observation per arm is shown below for transparency (no values are removed:
# any outlier rule must be pre-registered, not chosen after seeing results).

# %%
print("max sum_gamerounds by arm:", df.groupby("version")["sum_gamerounds"].max().to_dict())
print(
    "99.9th percentile by arm :",
    df.groupby("version")["sum_gamerounds"].quantile(0.999).round(1).to_dict(),
)

# %% [markdown]
# ## 4. Limitations
#
# - Exploratory; no pre-registered plan or practical threshold.
# - Intended allocation undocumented; SRM result above is conditional on an assumed 50/50 split.
# - No install timestamps or pre-experiment covariates (no CUPED on real data; see Simulation Lab).
# - `sum_gamerounds` window and retention definitions as described by the source; not independently verified.
# - License unknown: raw data must not be redistributed.

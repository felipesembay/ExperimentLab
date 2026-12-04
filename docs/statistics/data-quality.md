# Data Quality & Experiment Validation — Specification (MVP)

Each check: `id`, required column roles, statistic, severity rule, message template. Thresholds are defaults, configurable per experiment and recorded in the run.

| ID | Check | Requires | Default rule |
|---|---|---|---|
| DQ-01 | Missing values per mapped column | mapping | treatment/user_id missing > 0 → critical; outcome missing > 5 % → warning, > 20 % → critical (attrition risk) |
| DQ-02 | Exact duplicate rows | — | > 0 → warning |
| DQ-03 | Duplicate units (same user_id, same arm) | user_id | > 0.1 % → warning |
| DQ-04 | Multi-assignment (user in >1 arm) | user_id, treatment | > 0 → warning; > 1 % → critical |
| DQ-05 | Invalid treatment values | treatment labels | any unmapped label → critical |
| DQ-06 | Assignment/exposure inconsistency (e.g. group vs landing_page) | consistency column | > 0 → warning; > 1 % → critical |
| DQ-07 | Impossible values (binary not in {0,1}, negative revenue, rate outside [0,1]) | metric specs | any → critical |
| DQ-08 | Outlier flags (robust z on log1p for skewed metrics; share beyond 99.9th pct) | continuous metric | informational unless > declared tolerance |
| DQ-09 | **SRM**: χ² goodness-of-fit of observed arm counts vs declared allocation | treatment + declared allocation | p < 0.001 → critical; no declared allocation → `insufficient_information` |
| DQ-10 | Covariate balance: SMD per pre-treatment covariate | covariates flagged pre_treatment | |SMD| > 0.1 → warning; > 0.25 → critical; none available → `insufficient_information` (does not block) |
| DQ-11 | Temporal consistency (timestamps outside planned window, non-monotonic) | timestamp | outside window > 1 % → warning |
| DQ-12 | Unit mismatch (analysis unit finer than randomization unit without cluster_id) | plan + mapping | → critical for confirmatory analyses unless cluster-robust method selected |

SMD (continuous) = (x̄_T − x̄_C)/√((s_T² + s_C²)/2); binary uses p(1−p) variances (Austin, 2009 — reference pending verification).

SRM: χ² = Σ (O_j − E_j)²/E_j, df = arms − 1. With very large n, tiny deviations become significant — report observed vs expected ratio alongside p-value. Threshold p < 0.001 follows practice described by Fabijan et al. (2019) / Kohavi et al. (2020) (references pending verification).

## Overall status
critical present → `invalid`; else warning → `warning`; else any check required by the plan skipped for missing information → `insufficient_information`; else `valid`.

## Wording rules
- Passing SRM/balance: "No sample ratio mismatch detected at the configured threshold. This does not prove that randomization was implemented correctly."
- Never label a dataset "randomized" on the basis of checks alone.

## Implementation & validation (T1.9, 2026-12-03)
- Code: `experimentlab.quality` (`config.py`: `QualityConfig`, `Thresholds`; `checks.py`: DQ-01…DQ-12; `report.py`: overall status).
- Tests: `tests/unit/test_quality.py` — one synthetic fixture per check, SRM vs `scipy.stats.chisquare` (3 arms), SMD closed form, property-based test of the overall-status rule.
- DQ-08 evidence includes `max_robust_z` per metric: on log1p scale an extreme value can stay below the z = 5 flag (Cookie Cats: max 49,854 rounds not flagged), so the maximum is exposed for review.
- Real-data runs (notebooks/): Marketing A/B and Cookie Cats → `insufficient_information` because the intended allocation is undocumented.

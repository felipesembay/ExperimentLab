# Statistical Conventions

- Arms: control C, treatments T₁…T_m. Differences are always **treatment − control**.
- Sample sizes n_C, n_T; allocation ratio k = n_T / n_C.
- Binary metric: p̂_j = x_j / n_j. Continuous: ȳ_j, s_j².
- **Absolute lift** Δ = θ_T − θ_C. **Relative lift** r = θ_T/θ_C − 1 (undefined if θ_C = 0 → reported as `null` with warning).
- Default sidedness: two-sided. One-sided tests only if declared in the locked plan (direction fixed in advance).
- Default α = 0.05, power = 0.80 (user-configurable; defaults are conventions, not recommendations for every context).
- Confidence level reported = 1 − α (two-sided) unless specified.
- p-values reported with full precision internally; UI shows `< 0.0001` below that threshold.
- Estimand is stated explicitly in every result (e.g. "difference in means of per-user revenue, ITT population").
- Analyses are **intention-to-treat** by assigned arm unless the plan states otherwise.
- RNG: `numpy.random.Generator(PCG64(seed))`; seeds recorded per run; child streams via `SeedSequence.spawn` for parallel Monte Carlo.

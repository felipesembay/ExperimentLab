# Power Analysis — Specification (MVP)

Prospective power only. Post-hoc "observed power" is a deterministic function of the p-value and is never computed or displayed (Hoenig & Heisey, 2001 — reference pending verification).

## 1. Two proportions (normal approximation, unpooled under H₁)
Let p_C = baseline, p_T = p_C + Δ (absolute) or p_C(1 + r) (relative), k = n_T/n_C, z_a = Φ⁻¹(1 − α/2) (two-sided) or Φ⁻¹(1 − α), z_b = Φ⁻¹(power).

Default formula (variance under H₀ pooled at p̄ = (p_C + k p_T)/(1+k), under H₁ unpooled):

n_C = [ z_a √( p̄(1−p̄)(1 + 1/k) ) + z_b √( p_C(1−p_C) + p_T(1−p_T)/k ) ]² / Δ²,  n_T = k·n_C

- Solve-for-power: invert analytically. Solve-for-MDE: root-finding (Brent) on Δ.
- Alternative methods exposed: Cohen's h arcsine (cross-check with `statsmodels.stats.power.NormalIndPower` + `proportion_effectsize`).
- Validation: (a) against statsmodels within relative tolerance 1 % (methods differ slightly in variance choice; exact equality not expected); (b) Monte Carlo: simulated power at computed n within ±0.015 of target (see validation-protocol).
- Limitations: inaccurate for very rare events / small n (np < ~10) → warn and offer exact/simulation-based power (Phase 3).

## 2. Two means
n_C = (z_a + z_b)² (σ_C² + σ_T²/k) / Δ²  (Welch-type normal approximation), plus a t-based refinement by iteration using noncentral t (cross-check `statsmodels TTestIndPower` for equal variances).
Inputs: σ from historical data (user-provided); UI warns that σ misspecification is the main source of error and offers sensitivity curve.

## 3. Multi-arm (m treatments vs shared control)
Per-comparison α* from declared strategy: Bonferroni α/m (conservative; Holm gives same first-step guarantee, so sizing with α/m is safe). Optimal control allocation option k_C = √m relative to each treatment (Dunnett-style heuristic, documented as heuristic).

## 4. Cluster randomization
DEFF = 1 + (m̄ − 1)·ICC for equal cluster size m̄; with variable sizes DEFF = 1 + ((CV² + 1)m̄ − 1)·ICC (Eldridge et al., 2006 — reference pending verification). n_cluster-design = n_individual × DEFF; number of clusters = ceil(n / m̄). Warn when clusters per arm < 20 (normal approximation unreliable).

## 5. Duration
days = ceil( n_total / (daily_eligible_traffic × exposure_fraction) ). Report also with weekly rounding (recommend full weeks to cover day-of-week effects — convention from Kohavi et al. 2020). Never treat duration as a stopping rule.

## 6. Outputs
`{n_control, n_treatment(s), n_total, power, mde_absolute, mde_relative, alpha_per_comparison, deff, duration_days, method, assumptions[], warnings[]}` + curve series for charts.

## 7. Implementation & validation (T1.3, 2026-12-03)
- Code: `experimentlab.power` — `proportions.py`, `means.py`, `multi_arm.py`, `cluster.py`, `duration.py`, `curves.py`.
- Means use the noncentral t (Welch df by default; Student df with `equal_variances=True`). SciPy's `nct.cdf` returns NaN in extreme lower tails; the code falls back to the normal approximation there (value ≈ 0).
- Reference tests (`tests/reference/test_power_reference.py`): proportions vs `statsmodels.power_proportions_2indep` (rtol 1e-2; statsmodels adds the opposite-tail probability), means vs `TTestIndPower` (rtol 1e-10 for Student df), closed-form hand computation for proportions.
- Monte Carlo: achieved power at designed n — z-test 0.7985, Welch 0.7995 (target 0.80, R = 4,000) — docs/reports/validation/.
- One-sided tests assume the declared direction; `direction` changes the proportion variance (n differs for increase vs decrease).


## 8. HTTP implementation (T2.8, 2026-12-04)

[Power API](../architecture/power-api.md) exposes the existing engine methods for
sample size, planned fixed-n power, inverse MDE, multi-arm sizing, DEFF inflation,
duration and curves. No numerical implementation or validation tolerance changed.
Typed envelopes retain method, assumptions/warnings, engine version and declared
direction. Fixed-design power can saturate at 0/1, so its HTTP contract supports the
closed interval; the unchanged sample-sizing PowerResult reports a target in (0,1).
Curves compose scalar engine calls and retain options/per-point warnings. The
HTTP support bounds and fractional modeled-count convention are explicit in the
API document. No observed outcomes/p-values or retrospective power mode is accepted.

# Statistical Validation Protocol

Pre-registered acceptance criteria. Defined in Phase 0 **before** any implementation or test run; changing a tolerance requires an ADR-style note in this file's changelog with justification.

## 1. Reference agreement (deterministic)
| Case | Tolerance |
|---|---|
| Same formula as reference (e.g. Welch t vs SciPy, χ² vs SciPy) | `rtol=1e-10, atol=1e-12` |
| Same estimand, different numerical approach (e.g. power via our formula vs statsmodels) | `rtol=1e-2` and documented reason |
| Closed-form known values (textbook examples) | `rtol=1e-6` |
| Bootstrap/permutation with fixed seed vs same algorithm | identical (bitwise) within a platform; across library versions `rtol=1e-8` |

## 2. Monte Carlo acceptance
R = number of replications. For a target probability π, MC standard error = √(π(1−π)/R). Acceptance band = π ± 3·SE (≈ 0.27 % false-failure rate per check if the method is exact).

| Property | R (full / PR-fast) | Target | Band (full, R = 20,000) | Band (fast, R = 4,000) |
|---|---|---|---|---|
| Type I error at α = 0.05 | 20,000 / 4,000 | 0.05 | [0.0454, 0.0546] | [0.0397, 0.0603] |
| 95 % CI coverage | 20,000 / 4,000 | 0.95 | [0.9454, 0.9546] | [0.9397, 0.9603] |
| Power at designed n (target 0.80) | 20,000 / 4,000 | 0.80 | [0.7915, 0.8085] (± 0.0085) | [0.781, 0.819] |
| Bias of point estimator | 20,000 | 0 | |mean error| ≤ 3·SD/√R | |

Notes:
- Asymptotic methods are only required to meet bands in their **declared validity regime** (e.g. z-test with n·p ≥ 10 per arm). Outside it, tests document the observed behaviour (expected to fail) rather than assert success — e.g. Wald CI under-coverage for rare events is a documented, tested limitation.
- Power checks of normal-approximation formulas use a band of ± 0.015 around target, because the formula itself is approximate (declared here in advance).
- Bootstrap CI coverage for skewed data: required band widened to [0.93, 0.96] for n ≥ 200 per arm (bootstrap is first/second-order accurate only); documented limitation for smaller n.
- Peeking demonstration: no acceptance band — reports empirical inflation; regression test asserts inflation > 0.08 at 10 looks with α = 0.05 (known qualitative behaviour) and stays deterministic with fixed seed.

## 3. Scenario grid (MVP)
No effect; positive; negative; small n (n = 30/arm); unbalanced (90/10); rare conversion (p = 0.005); heteroscedastic (σ_T = 3σ_C); skewed (lognormal σ=1.5); outliers (1 % contamination ×100); missing outcomes (MCAR 10 %); 3 arms; clustered (ICC 0.05) — the last to demonstrate naive-test failure.

## 4. Execution
- `pytest -m "not mc"` — unit + reference (every PR).
- `pytest -m "mc and fast"` — PR, ≤ 60 s.
- `pytest -m mc` — full, nightly/manual; results written to `docs/reports/validation/` with seed, versions, hardware.
- Seeds fixed per test; a failing band must not be "fixed" by changing the seed.

## 5. Changelog and recorded outcomes

### 2026-12-03 — first full run (T1.11)
**Recorded failures (not hidden, tolerances unchanged):**

1. *Bootstrap BCa coverage, lognormal σ = 1, n = 200 per arm, mean difference.* Pre-registered band [0.93, 0.96]. Observed 0.9265 (R = 2,000, test seed) and 0.9237 ± 0.0027 (R = 10,000, investigation seed 999). **Acceptance failed.** In the same scenario Welch's t-interval covered 0.9537 ± 0.0015. Conclusion: BCa for a skewed mean difference under-covers at n = 200; Welch remains the default for mean differences and the bootstrap is presented as complementary. The test now *documents* the under-coverage (asserts coverage < 0.95) instead of asserting success.
2. *Rare-event Wald under-coverage.* The hypothesis that Wald under-covers at p = 0.005, n = 200 was wrong as a test design: with effect 0, many replications have zero successes in both arms, producing a degenerate interval [0, 0] that trivially "covers" 0 (observed 0.984). Investigation (R = 20,000) at p_C = 0.01, n = 200: Wald 0.945 (effect 0.01), Newcombe 0.98 (conservative). Wald under-coverage was **not** demonstrated in this regime; the test now asserts only the documented property that Newcombe is conservative here (coverage ≥ 0.95 − 3·SE) and records the Wald value.

**Protocol amendments (apply only to tests added after this date):**
- Coverage bands for approximate (non-exact) methods must include Monte Carlo error: accept if the estimate lies in [L − 3·SE_MC, U + 3·SE_MC], with SE_MC computed at the band edge. This is not applied retroactively to item 1.
- New pre-registered criterion (written before running): BCa coverage for the same lognormal σ = 1 scenario at **n = 1,000 per arm**, R = 10,000, seed 208, must lie in [0.93 − 3·SE, 0.96 + 3·SE] with SE = √(0.93·0.07/10000) ≈ 0.00255 → [0.9223, 0.9677]. Note this band is still wide relative to the n = 200 result; the point estimate is reported alongside the verdict. Outcome recorded in the next entry.

### 2026-12-03 — outcome of the pre-registered n = 1,000 criterion
BCa coverage (lognormal σ = 1, n = 1,000 per arm, R = 10,000, seed 208): **0.9374** — within [0.9223, 0.9677], **passed**. Welch coverage at n = 200 in the same scenario (R = 20,000, seed 209) within the standard band — passed. Guidance derived: for heavily skewed metrics, the bootstrap interval should be reported with a warning when n < 1,000 per arm (implemented as a diagnostic in T1.10/T2.x).

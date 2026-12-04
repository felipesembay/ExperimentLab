# Monte Carlo validation report — 2026-12-04

Synthetic data only. Acceptance criteria: docs/statistics/validation-protocol.md. Gate: `uv run pytest -m mc` (these numbers are recorded from the same scenarios and seeds).

## Environment
- engine `experimentlab` 0.1.0, git uncommitted
- Python 3.12.13, numpy 2.5.5, scipy 1.18.1, statsmodels 0.15.0
- Linux 6.14.0-33-generic, CPU: AMD Ryzen 7 5700X 8-Core Processor, 16 logical cores, workers=8
- wall time 186 s

## Results

Band = generic nominal ± 3·SE_MC. Where the Criterion column states a scenario-specific rule (pre-registered bands, documented failures, demonstrations), that rule is the acceptance criterion. `rejection_rate` under a true effect is power; `ci_coverage` for Mann–Whitney refers to the Hodges–Lehmann shift interval.

| Scenario | Criterion | R | seed | Estimate | Value | MC SE | Band |
|---|---|---|---|---|---|---|---|
| z-test, p=0.10, n=2000/arm, Wald | type I & coverage in ±3SE band | 4,000 | 101 | rejection_rate | 0.0467 | 0.0033 | [0.0397, 0.0603] |
| z-test, p=0.10, n=2000/arm, Wald | type I & coverage in ±3SE band | 4,000 | 101 | ci_coverage | 0.9527 | 0.0034 | [0.9397, 0.9603] |
| z-test, p=0.10, n=2000/arm, Wald | type I & coverage in ±3SE band | 4,000 | 101 | bias | 0.0001 | 0.0002 | [-0.0005, 0.0005] |
| z-test, p=0.10, n=2000/arm, Wald | type I & coverage in ±3SE band | 4,000 | 101 | rmse | 0.0095 | — | — |
| z-test, p=0.10, n=2000/arm, Newcombe | type I & coverage in ±3SE band | 4,000 | 102 | rejection_rate | 0.0510 | 0.0035 | [0.0397, 0.0603] |
| z-test, p=0.10, n=2000/arm, Newcombe | type I & coverage in ±3SE band | 4,000 | 102 | ci_coverage | 0.9493 | 0.0035 | [0.9397, 0.9603] |
| z-test, p=0.10, n=2000/arm, Newcombe | type I & coverage in ±3SE band | 4,000 | 102 | bias | 0.0002 | 0.0002 | [-0.0005, 0.0005] |
| z-test, p=0.10, n=2000/arm, Newcombe | type I & coverage in ±3SE band | 4,000 | 102 | rmse | 0.0096 | — | — |
| z-test, p=0.10, 9000 vs 1000 | type I & coverage in ±3SE band (R=20k) | 20,000 | 103 | rejection_rate | 0.0500 | 0.0015 | [0.0454, 0.0546] |
| z-test, p=0.10, 9000 vs 1000 | type I & coverage in ±3SE band (R=20k) | 20,000 | 103 | ci_coverage | 0.9482 | 0.0016 | [0.9454, 0.9546] |
| z-test, p=0.10, 9000 vs 1000 | type I & coverage in ±3SE band (R=20k) | 20,000 | 103 | bias | -0.0000 | 0.0001 | [-0.0002, 0.0002] |
| z-test, p=0.10, 9000 vs 1000 | type I & coverage in ±3SE band (R=20k) | 20,000 | 103 | rmse | 0.0100 | — | — |
| z-test power at designed n=3841/arm | power within ±0.019 of 0.80 | 4,000 | 104 | rejection_rate | 0.7985 | 0.0063 | [0.7810, 0.8190] |
| z-test power at designed n=3841/arm | power within ±0.019 of 0.80 | 4,000 | 104 | ci_coverage | 0.9403 | 0.0037 | [0.9397, 0.9603] |
| z-test power at designed n=3841/arm | power within ±0.019 of 0.80 | 4,000 | 104 | bias | 0.0000 | 0.0001 | [-0.0003, 0.0003] |
| z-test power at designed n=3841/arm | power within ±0.019 of 0.80 | 4,000 | 104 | rmse | 0.0074 | — | — |
| Newcombe, rare events p_C=0.01, +0.01, n=200 | coverage ≥ 0.95 − 3SE (conservative) | 4,000 | 105 | rejection_rate | 0.1133 | 0.0050 | — |
| Newcombe, rare events p_C=0.01, +0.01, n=200 | coverage ≥ 0.95 − 3SE (conservative) | 4,000 | 105 | ci_coverage | 0.9828 | 0.0021 | [0.9397, 0.9603] |
| Newcombe, rare events p_C=0.01, +0.01, n=200 | coverage ≥ 0.95 − 3SE (conservative) | 4,000 | 105 | bias | -0.0001 | 0.0002 | [-0.0006, 0.0006] |
| Newcombe, rare events p_C=0.01, +0.01, n=200 | coverage ≥ 0.95 − 3SE (conservative) | 4,000 | 105 | rmse | 0.0121 | — | — |
| Welch, n=200 vs 50, sd ratio 3 | type I & coverage in band | 4,000 | 201 | rejection_rate | 0.0465 | 0.0033 | [0.0397, 0.0603] |
| Welch, n=200 vs 50, sd ratio 3 | type I & coverage in band | 4,000 | 201 | ci_coverage | 0.9535 | 0.0033 | [0.9397, 0.9603] |
| Welch, n=200 vs 50, sd ratio 3 | type I & coverage in band | 4,000 | 201 | bias | -0.0126 | 0.0067 | [-0.0202, 0.0202] |
| Student, n=200 vs 50, sd ratio 3 | documented failure: type I > 0.08 | 4,000 | 202 | rejection_rate | 0.2435 | 0.0068 | [0.0397, 0.0603] |
| Student, n=200 vs 50, sd ratio 3 | documented failure: type I > 0.08 | 4,000 | 202 | ci_coverage | 0.7565 | 0.0068 | [0.9397, 0.9603] |
| Student, n=200 vs 50, sd ratio 3 | documented failure: type I > 0.08 | 4,000 | 202 | bias | 0.0053 | 0.0067 | [-0.0202, 0.0202] |
| Welch power at designed n=285/285 | power within ±0.019 of 0.80 | 4,000 | 203 | rejection_rate | 0.7995 | 0.0063 | [0.7810, 0.8190] |
| Welch power at designed n=285/285 | power within ±0.019 of 0.80 | 4,000 | 203 | ci_coverage | 0.9565 | 0.0032 | [0.9397, 0.9603] |
| Welch power at designed n=285/285 | power within ±0.019 of 0.80 | 4,000 | 203 | bias | -0.0019 | 0.0017 | [-0.0050, 0.0050] |
| Welch, normal n=500/arm | type I & coverage in band (R=20k) | 20,000 | 204 | rejection_rate | 0.0503 | 0.0015 | [0.0454, 0.0546] |
| Welch, normal n=500/arm | type I & coverage in band (R=20k) | 20,000 | 204 | ci_coverage | 0.9497 | 0.0015 | [0.9454, 0.9546] |
| Welch, normal n=500/arm | type I & coverage in band (R=20k) | 20,000 | 204 | bias | -0.0002 | 0.0004 | [-0.0013, 0.0013] |
| Mann–Whitney, lognormal σ=1.5, n=300 | type I in band | 4,000 | 205 | rejection_rate | 0.0480 | 0.0034 | [0.0397, 0.0603] |
| Mann–Whitney, lognormal σ=1.5, n=300 | type I in band | 4,000 | 205 | ci_coverage | 0.9520 | 0.0034 | [0.9397, 0.9603] |
| Mann–Whitney, lognormal σ=1.5, n=300 | type I in band | 4,000 | 205 | bias | 0.0048 | 0.0364 | [-0.1093, 0.1093] |
| Welch, lognormal σ=1, n=2000 | type I in band | 4,000 | 206 | rejection_rate | 0.0515 | 0.0035 | [0.0397, 0.0603] |
| Welch, lognormal σ=1, n=2000 | type I in band | 4,000 | 206 | ci_coverage | 0.9485 | 0.0035 | [0.9397, 0.9603] |
| Welch, lognormal σ=1, n=2000 | type I in band | 4,000 | 206 | bias | 0.0044 | 0.0066 | [-0.0198, 0.0198] |
| Bootstrap BCa, lognormal σ=1, n=200 | pre-registered [0.93, 0.96] — FAILED, documented | 2,000 | 207 | rejection_rate | 0.1625 | 0.0082 | — |
| Bootstrap BCa, lognormal σ=1, n=200 | pre-registered [0.93, 0.96] — FAILED, documented | 2,000 | 207 | ci_coverage | 0.9265 | 0.0058 | [0.9354, 0.9646] |
| Bootstrap BCa, lognormal σ=1, n=200 | pre-registered [0.93, 0.96] — FAILED, documented | 2,000 | 207 | bias | 0.0522 | 0.0295 | [-0.0885, 0.0885] |
| Welch, same skewed scenario n=200 | coverage in band (R=20k) | 20,000 | 209 | rejection_rate | 0.1290 | 0.0024 | — |
| Welch, same skewed scenario n=200 | coverage in band (R=20k) | 20,000 | 209 | ci_coverage | 0.9543 | 0.0015 | [0.9454, 0.9546] |
| Welch, same skewed scenario n=200 | coverage in band (R=20k) | 20,000 | 209 | bias | 0.0003 | 0.0093 | [-0.0278, 0.0278] |
| Bootstrap BCa, lognormal σ=1, n=1000 | pre-registered [0.9223, 0.9677] | 10,000 | 208 | rejection_rate | 0.4162 | 0.0049 | — |
| Bootstrap BCa, lognormal σ=1, n=1000 | pre-registered [0.9223, 0.9677] | 10,000 | 208 | ci_coverage | 0.9374 | 0.0024 | [0.9435, 0.9565] |
| Bootstrap BCa, lognormal σ=1, n=1000 | pre-registered [0.9223, 0.9677] | 10,000 | 208 | bias | 0.0000 | 0.0059 | [-0.0177, 0.0177] |
| Peeking: 10 unadjusted looks, n=1000/arm | demonstration: any-look type I > 0.08 | 4,000 | 301 | type_i_error_any_look | 0.1968 | 0.0063 | — |
| Peeking: 10 unadjusted looks, n=1000/arm | demonstration: any-look type I > 0.08 | 4,000 | 301 | type_i_error_final_only | 0.0520 | 0.0035 | [0.0397, 0.0603] |
| Naive Welch on clustered data, ICC 0.05, 20×50 | demonstration: type I > 0.15 | 2,000 | 302 | type_i_error | 0.2880 | 0.0101 | [0.0354, 0.0646] |

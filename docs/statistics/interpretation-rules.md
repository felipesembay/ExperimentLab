# Interpretation Rules (templates & future AI layer)

## Required
- State the estimand and the population (ITT) in plain language.
- Always pair a point estimate with its interval and level.
- p-value: "If there were no true difference, a difference at least this large would be observed in about X % of repeated experiments (under the model assumptions)."
- Separate **facts** (numbers from the result) / **interpretation** / **recommendation**.
- Mention data-quality status first when not `valid`.
- Distinguish statistical significance from practical relevance (MDE threshold).
- Label exploratory analyses (not matching locked plan) as exploratory.

## Forbidden (tested by negative string checks)
- "probability that the null hypothesis is true" / "probability the result is due to chance".
- "proves" / "confirms there is no effect" for non-significant results → use "inconclusive; the data are compatible with effects between L and U".
- "X % chance the treatment is better" in frequentist output (allowed only in Bayesian output with the posterior stated).
- "observed power".
- Causal language for observational data without stated identification assumptions.
- Rollout recommendation when quality status is `invalid`.

## Business interpretation
Financial translations are labelled **projections conditional on assumptions** (listed), propagate the CI (not only the point estimate), and never extrapolate beyond the tested population without saying so.

## Implementation (T1.10, 2026-12-03)
`experimentlab.interpretation.interpret(result, locale="en"|"pt-BR", quality=…, exploratory=…)`. Templates in `interpretation/templates.py`; locale-aware decimals; estimand phrases per method. Negative tests for forbidden phrasings across all MVP methods and both locales: `tests/unit/test_interpretation.py`.

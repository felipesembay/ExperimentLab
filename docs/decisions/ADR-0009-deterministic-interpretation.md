# ADR-0009 — Deterministic interpretations; LLM as a later layer

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Results need statistical and business interpretations from Phase 1, but the AI Analyst is Phase 7. LLM text can misstate p-values or invent numbers.

## Decision
Phase 1–2 interpretations come from **deterministic templates** in `experimentlab.interpretation`, parameterised only by fields of `AnalysisResult`, governed by docs/statistics/interpretation-rules.md and unit-tested (including negative tests for forbidden phrasings, e.g. "probability the null is true", "proves no effect"). In Phase 7 the LLM receives the structured result **plus** the templated interpretation and may only explain/expand; a factuality checker verifies every number in LLM output exists in the input payload.

## Consequences
+ Correct, auditable text from day one; i18n-friendly (templates per locale). − Less fluent prose until Phase 7.


## T2.9 reporting extension (2026-12-04)

The engine interpreter accepts a validated optional comparison-family context.
Raw and adjusted p-values are narrated separately; rejection uses the declared
family procedure, and pointwise intervals do not produce simultaneous practical
claims. Both locale templates remain deterministic. This extends reporting only;
frequentist/multiplicity formulas and validation tolerances are unchanged.

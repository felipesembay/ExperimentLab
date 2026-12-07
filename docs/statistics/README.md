# Statistical Specifications

Each method gets a spec **before** implementation, with: theory, mathematical formulation, hypotheses, assumptions, implementation notes, validation tests, limitations, references (verified only — see [../references.md](../references.md)).

| Doc | Scope | Phase | Status |
|---|---|---|---|
| [conventions.md](conventions.md) | Notation, estimands, sidedness, lift definitions | 1 | Final (v1) |
| [power-analysis.md](power-analysis.md) | Two proportions, two means, unequal allocation, multi-arm, cluster DEFF, duration | 1 | Implemented |
| [frequentist-mvp.md](frequentist-mvp.md) | Proportion tests, t-tests, Mann–Whitney, bootstrap, permutation, effect sizes, multiplicity | 1 | Implemented |
| [data-quality.md](data-quality.md) | Integrity checks, SRM, SMD balance, severity rules | 1 | Implemented |
| [validation-protocol.md](validation-protocol.md) | Reference & Monte Carlo acceptance criteria (pre-registered tolerances) | 1 | Active (2 recorded failures) |
| [interpretation-rules.md](interpretation-rules.md) | Allowed / forbidden phrasings for templates | 1 | Implemented |
| [multi-arm.md](multi-arm.md) | Classical/Welch ANOVA and Kruskal–Wallis omnibus inference | 3 | Implemented and validated (T3.1) |
| bayesian.md, sequential.md, variance-reduction.md | | 3 | Not started |
| causal.md, uplift.md | | 4–5 | Not started |

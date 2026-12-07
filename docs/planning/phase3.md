# Phase 3 — Advanced experimentation

Owner authorized start on 2026-12-07. Dependency M2 is DONE, including T2.21 and
final CI 47857919627 (engine/web/12-case Compose E2E success). TASKS.md defines
T3.0–T3.20 (~150 focused hours, estimates rather than a completion promise).

## Delivery order

1. T3.0 defines this gate and backlog. T3.1 adds omnibus A/B/n engine methods;
   T3.2 adds post-hoc families. Existing pairwise-vs-control runs stay compatible.
2. T3.3–T3.6 add equivalence/NI, cluster inference, ratios and variance reduction.
   Scientific specs and fixed validation designs must precede each method.
3. T3.7–T3.10 add Bayesian models, starting with light conjugate implementations.
   An explicit optional-dependency spike precedes PyMC; convergence failures cannot
   produce trustworthy-looking summaries. Bayesian outputs need typed posterior
   semantics and must not reuse frequentist p-value fields.
4. T3.11–T3.13 add sequential designs/always-valid inference and advanced synthetic
   simulation. Optional stopping guarantees are model-specific and must be tested;
   a repeated fixed-horizon p-value is not sequential inference.
5. T3.14 connects verified methods to immutable plans/jobs/replay/export and
   owner-scoped storage; T3.15–T3.17 expose functional EN/pt-BR UI. Method-specific
   states and diagnostics precede new pages. Engine-only tasks do not imply public
   UI availability or permission to run heavy models on the 512 MiB demo.
6. T3.18 reviews real dataset licenses before ingestion/redistribution; T3.19 adds
   bounded Excel/JSON uploads. Unknown licenses use clearly synthetic fallback
   examples instead of claiming permission. T3.20 validates and closes M3.

No speculative packages/pages for later phases. Phases 4–9 remain epic-level.
No new paid resources, provider changes or deployments are required for T3.0/3.1.

## M3 exit criteria

- Every listed method has a prior spec (theory, assumptions, formulas, limitations,
  verified references and tests), reference agreement and relevant null/coverage/
  optional-stopping MC evidence under docs/statistics/validation-protocol.md.
  No failure hidden through seed changes, relaxed tolerances or skipped tests.
- Core public analyses return typed result contracts. Null/omnibus hypotheses,
  posterior claims, equivalence margins, rank estimands and sequential guarantees
  remain distinct; no invented pairwise effect from an omnibus rejection.
- Multi-comparison families, CI coverage type, planned stopping rules, priors and
  pre-treatment covariates are explicit, persisted and validated before inference.
  Post-treatment adjustment is rejected; wrong analysis/randomization units cannot
  produce confirmatory claims. New formal claims require decision-policy support.
- Actual PostgreSQL/API/worker tests cover ownership, provenance, replay/export,
  deterministic seeds, plan locks, audits and failure/resource behavior. Existing
  public curated snapshots remain historical and valid with their original build.
- EN/pt-BR flows expose delivered methods with uncertainty, quality and diagnostic
  gates; accessibility/browser/container checks pass. No empty placeholders.
- Full unit/reference, strict types/imports/lint, coverage gates and prescribed MC
  suites pass; report records seeds, versions, workload and observed limitations.
- Measured public-host support matrix explicitly disables unsuitable workloads;
  optional extras stay optional. Existing zero-cost quotas and auth protections
  remain. Deployment requires existing applicable owner authorization; new cost
  or infrastructure needs explicit authorization.
- README, TASKS, PROJECT_STATE, HANDOFF and CHANGELOG reflect actual evidence.

## T3.1 acceptance boundary

Implement `one_way_anova(groups, equal_variances=False)` and
`kruskal_wallis(groups)` in the engine only, using AnalysisResult unchanged.
Named arms, explicit mean-vs-rank hypotheses, both F degrees of freedom, missing
counts and assumptions/limitations must survive serialization. Missing outcomes
are counted/excluded, infinities and malformed inputs rejected, degeneracy yields
unavailable inference with warnings. No automatic normality/variance pre-tests,
pairwise claims, omnibus lift/CI or method switching. Reference and fixed-seed MC
criteria are predeclared in docs/statistics/multi-arm.md before implementation.

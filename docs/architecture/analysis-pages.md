# Quality, frequentist and basic simulation pages (T2.17)

Acceptance defined before implementation. Dependencies T2.9/T2.14 DONE.
- Authenticated quality/frequentist pages select owned experiment and plan version,
  authorized dataset/version and a matching immutable mapping. Explicit metric
  methods/resampling/alpha/seed/covariates; no automatic method switching.
- Enqueue and poll durable jobs; stop polling terminal states, handle pending,
  failure, permission and missing-input errors. Show quality before inference,
  synthetic/observational/exploratory/confirmatory flags and complete provenance.
- Reuse QualityDashboard, compatible additive confidence/forest plots and rate
  plots without mislabelling odds ratios, rank estimands or omnibus results. Raw
  and adjusted p-values stay separate, pointwise intervals are labelled. No ship
  action for invalid/exploratory runs. Deterministic server interpretations retained.
- Basic Simulation Lab calls existing engine scenarios through a bounded job API;
  see ../statistics/simulation-lab.md. Keep synthetic status/seed/MC uncertainty
  visible. No numerical calculations or simulated experiment results in browser JS.
- New job output stays owner-scoped, fenced, atomic and below the existing payload
  cap. Reuse jobs.payload for small validated simulation summaries, not raw arrays;
  analysis_runs contracts remain unchanged. No new schema/dependencies required.
- EN/pt-BR, accessible tables/plots, Vitest and real PostgreSQL/worker/Chrome E2E.
  No placeholder pages, relaxed statistical checks or fabricated data/metrics.

## Routes and operation

EN/pt-BR `/quality` and `/analysis` use the existing experiment-run POST and
owner-scoped `/runs/{id}` GET. Inputs must be selected explicitly, including the
plan version and mapping. All pickers paginate rather than silently taking the
latest version. A run UUID can also be loaded directly (`?run=...` supported).
Methods follow the declared plan initially; explicit overrides remain subject to
the server's eligibility checks. No normality-driven selection or browser inference.
Only mapped, explicitly declared pre-treatment covariates can be submitted.

Quality checks precede inference in the document order. All results retain method,
estimand, assumptions, limitations, excluded outcomes, practical category,
deterministic interpretation, full contract, family metadata and provenance.
Finite additive CIs use the existing interval plot. Odds ratios keep their own
scale and interval method; rank inference labels the separate Hodges–Lehmann
shift assumption. Missing/unbounded bounds are explicit, never replaced with zero.
Binary rates use engine arm summaries and are labelled descriptive. Charts retain
keyboard-accessible data tables. No release/ship control is provided here.

`/simulation` accepts known synthetic generator parameters only. Authenticated
`POST /api/v1/simulations` returns202 and `GET /api/v1/simulations/{id}` retrieves an
owner-scoped job envelope (401 anonymous;404 absent/foreign/non-simulation ID).
The request discriminant is `scenario`: binary, continuous or peeking. The body
is capped at16KiB, with extra keys/invalid combinations rejected422 before enqueue.
Bounds are in [simulation-lab.md](../statistics/simulation-lab.md). Pending capacity
is shared with analysis jobs (8 per owner); overload429; missing build503.
POST retains existing Origin/CSRF/rate/session guards, including read-only denial.

The `simulation.run` CLI registry executes the existing core with `n_jobs=1`.
Request/build/lock/source hashes and seed are frozen before enqueue and checked
again by the worker. Hard job deadline300s, one attempt. Fenced publication validates
result type/scenario/parameters/seed/replication count/estimate identities and
finite rates, then atomically appends a compact result to jobs.payload with audit.
The combined payload must fit64KiB. No new table or migration. Failed jobs expose
safe codes; partial or stale results never become visible. The API never returns
lease credentials or raw simulation arrays.

Polling runs only while queued/running, stops on terminal states or query errors,
and offers explicit retry after read errors. Writes are never retried automatically.
Both interfaces label synthetic/non-confirmatory simulation status and distinguish
MC SE/validation target bands from experimental confidence intervals. Continuous
RMSE is intentionally absent because the underlying engine does not supply it.

Production requires API and worker to share `EXPERIMENTLAB_GIT_SHA`, the actual
lock manifest (`EXPERIMENTLAB_LOCK_PATH`) and identical source/dependencies, as for
analysis runs. The disposable E2E/preview runner configures these, starts a real
worker and cleans its own services. It resets auth-limit counters only between
independent spec files in its exclusively owned temporary database; application
limits and backend security tests remain unchanged.

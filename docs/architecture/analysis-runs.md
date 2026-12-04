# Durable quality and frequentist runs (T2.9)

Implements FR-TRK-01, FR-DQ-03 and the quality-first execution portion of the MVP.
Depends on completed T2.4/T2.7. Uses [jobs](jobs.md), [uploads/mapping](uploads.md),
[authentication](authentication.md), [frequentist methods](../statistics/frequentist-mvp.md),
[data quality](../statistics/data-quality.md) and
[interpretation rules](../statistics/interpretation-rules.md). No numerical test,
correction formula or validation tolerance was changed. Engine reporting gained
validated optional multiplicity context to keep raw/adjusted p-value wording correct.

## HTTP flow and configuration

Use an existing owned experiment and plan version, plus an authorized dataset
version/mapping. T2.10 supplies experiment/plan creation and locking routes; see
[experiments.md](experiments.md).

`POST /api/v1/experiments/{identifier}/runs` returns 202 and a typed RunView:

```json
{
  "run_type": "frequentist",
  "plan_version_id": "<uuid>",
  "dataset_version_id": "<uuid>",
  "mapping_id": "<uuid>",
  "seed": 0,
  "confirmatory_requested": true,
  "locale": "en"
}
```

Use run_type `quality` for quality-only work. Both types run the same quality suite;
a quality-only run never publishes confirmatory statistical conclusions.
`GET /api/v1/runs/{identifier}` polls queued/running/succeeded/failed state. Responses
include IDs, requested parameters, resolved analyses, classification (including
synthetic before completion), seed/build identifiers, timestamps, duration, current
confirmation flag, result/warnings and fixed job error code. Storage URIs, lease
tokens, credentials and raw dataset rows are never returned. Source snapshots are
stored in private run params for provenance; they are not client-supplied overrides.

Enqueue requires a signed-in user, current CSRF and allowed Origin. Polling is also
authenticated and owner-scoped, even for runs over public inputs. Anonymous demo
visitors do not enqueue jobs or gain access to private runs. Parent mismatches and
missing/foreign UUIDs give the same 404; body/schema errors give 422. JSON bodies are
capped at 16 KiB on actual streamed bytes before parsing, without trusting
Content-Length. Existing IP/user rate limits apply. An actor-locked limit of eight
queued/running jobs per owner returns 429/Retry-After: 60 without creating an orphan.

Configure API **and worker** with the same immutable build and runtime environment:

- DATABASE_URL: restricted runtime login, after applying Alembic 0005 with the owner.
- EXPERIMENTLAB_GIT_SHA: explicit build commit (prefer the full SHA), required for
  enqueue/analysis execution. It is operator-supplied build identity, not a claim
  that a mutable local tree is clean. An actual source-tree digest is also recorded.
- EXPERIMENTLAB_LOCK_PATH: exact deployed uv.lock, defaults to uv.lock relative to
  working directory. Include that artifact in the API/worker image. Missing build/
  lock configuration fails enqueue with 503; reading existing runs is still possible.
- The same T2.5 object storage settings. Upload storage references are reconstructed
  from authorized metadata/checksums, never from a caller-provided URL/path.

Run `uv run --env-file .env python -m experimentlab_api.worker` (or `make worker`
with exported settings). The CLI registry now includes `system.ping` and
`analysis.run`; `--once` processes at most one ready job. Do not edit installed
Python source in place while processing jobs; roll API/workers as immutable builds.
An incompatible worker permanently rejects the job rather than silently computing
under a different build. Hosting/deployment still requires owner authorization.

## Snapshots and provenance

Enqueue validates experiment/plan/dataset/mapping ownership and all parent links,
then atomically inserts the job, run and queued audit. IDs remain database-generated;
the job payload carries only a fixed schema version. The handler finds its unique
linked run using the claim's owner and job ID, not payload ownership or import paths.

The run stores validated request/default analyses, normalized plan and mapping
snapshots, persisted mapping hash, plan hash, dataset SHA-256, classification, build
manifest and an input fingerprint. Canonical hashes use UTF-8 JSON with sorted keys,
compact separators, ensure_ascii=false and allow_nan=false. A locked plan's content
hash must equal the digest of `ExperimentPlan.model_dump(mode="json")`; T2.10
uses this same convention. Draft edits after enqueue do not rewrite the captured plan;
those runs remain exploratory. Locking before analysis is not proof that no person
has already inspected outcomes or that randomization was implemented correctly.

The build manifest records installed engine/dependency versions (NumPy, SciPy,
pandas, statsmodels, PyArrow), Python/platform, supplied commit, exact lock SHA-256
and actual installed core/API Python-source digest. The handler rechecks this
manifest and input/mapping/dataset identities before reading data. Completed
provenance includes all input/run IDs, hashes, classification, seed and input row
count; each AnalysisResult retains its own method parameters and computation time.
Seeds reproduce numerical resampling quantities on the same validated environment;
timestamps differ. This does not claim bitwise cross-platform identity.

## Explicit analysis selection

If analyses is omitted, each declared plan metric uses the plan's analysis_method.
There is no method selection from normality/variance tests or observed effects.
For heterogeneous plans or exploration, supply explicit entries:

```json
{
  "analyses": [
    {"metric_key": "conversion", "method": "two_proportion_ztest", "ci_method": "newcombe"},
    {"metric_key": "revenue", "method": "welch_t"}
  ]
}
```

This fragment accompanies the required run/input IDs. Metrics must be unique,
present in the plan and directly mapped outcomes. MVP supports binary, continuous
and count outcomes; ratio metrics remain a later phase. Different methods than the
single global locked-plan method, omitted declared metrics or nondefault inference
parameters are exploratory. The current plan contract does not pre-register a
per-metric method/covariate configuration; no stronger claim is fabricated.

Supported method IDs:

| Request method | Engine behavior |
|---|---|
| two_proportion_ztest | Pooled-H0 z test; explicit Newcombe(default)/Wald interval |
| fisher_exact | Conditional exact Fisher test/OR interval |
| chi_square | One omnibus 2×k Pearson test across all declared arms |
| logistic_regression | Explicit pairwise logistic model, HC1 default |
| welch_t / student_t | Explicit unequal-/equal-variance t test |
| mann_whitney_u | Stochastic dominance/rank estimand, not a median/mean test |
| bootstrap_ci | Two-sided mean-difference BCa(default)/percentile CI; no invented p-value |
| permutation_test | Seeded difference-in-means permutation test |

Binary methods require binary metrics; the remaining methods support continuous/
count metrics. One-sided inference must match a correctly hashed locked plan,
method, alpha and metric direction; bootstrap/omnibus chi-square are two-sided only.
All pairwise methods compare each noncontrol arm to the single declared control.
Primary MDE uses the plan's absolute value or a positive **historical** baseline for
relative MDE, never the observed control mean. Missing historical baseline prevents
confirmation; an unrelated primary MDE is not applied to secondary metrics.

Resampling seed defaults to 0 and is stored; counts default to 10000 with a strict
1000–20000 range. Statistical results carry AnalysisResult, not bare numbers.
Absent/invalid estimates are explicit comparison errors, not fabricated zeroes.

## Quality, missing data and families

The handler loads a verified Parquet snapshot using the recorded owner and checks
row count/schema. It applies the explicit treatment-label mapping in an analysis
view; unrecognized nonmissing labels remain detectable as an unmapped sentinel,
not silently reclassified as a valid arm. Stored data is never overwritten.
Quality uses declared plan allocation (not observed ratios), unit/metric roles,
optional time window and explicitly admitted pre-treatment covariates. Passing
SRM/balance is not proof of randomization.

Quality is computed before inferential methods. DQ-01…12 remain engine-owned;
nonfinite outcomes add a critical INPUT-01 validation check. Impossible/nonnumeric
outcomes can produce a quality report with an unavailable comparison rather than
dropping bad values. Existing engine missing-outcome handling is disclosed by the
comparison's missing_outcomes_excluded count. Duplicate/multi-assigned units,
unknown labels and outliers are not cleaned away. Valid arm comparisons can still
be shown for invalid datasets, with quality warnings and confirmation blocked.
Quality covers the plan's declared metrics, not inferred types for unused columns.

Pre-treatment covariates require explicit request declaration and a mapped
covariates/pre_experiment_metrics role. They feed quality balance checks; only
logistic regression uses them as adjustment inputs. The current plan cannot bind
that declaration, so such runs are not confirmatory. Missing/high-cardinality or
oversized adjusted logistic designs are not silently simplified or fit under a
changed estimand. Clustered/unit-mismatched data can produce exploratory naive
comparisons but cannot claim cluster-robust confirmatory inference.

Correction is applied through the engine within separate primary, secondary and
guardrail families, spanning all selected metrics/arm comparisons in that role.
Methods are the declared Holm/Bonferroni/BH; error_rate explicitly distinguishes
FWER from FDR and retains the procedures' assumptions. If a family is incomplete/
non-estimable or has no p-value, no corrected-family claim is fabricated.

Raw p-values remain in AnalysisResult.p_value; adjusted p-values and decisions
are stored in families and result.extra. Deterministic EN/pt-BR interpretation
keeps the raw tail-probability sentence tied to the raw p-value, and separately
reports the adjusted value used for rejection. Pointwise CIs are labelled as such;
for multi-test families they do not yield simultaneous practical-significance
claims. No p-value is interpreted as a posterior probability or non-significance
as proof of no effect. No rollout recommendation is authorized by an exploratory,
observational or otherwise limited run.

## Confirmation and fenced publication

Confirmation is derived, never accepted as a client result. It requires a matching
correctly hashed locked plan, all declared metrics/method/alpha/default parameters,
valid quality, estimable comparisons, supported method regime and appropriate
non-observational design. Intentional exploration, missing preregistration,
observational classification, warning/invalid/insufficient quality, unmatched
parameters/families, unavailable estimates, unregistered covariates, unsupported
clustering and missing relative-MDE baseline produce explicit reason codes.
Pending runs remain confirmatory=false until validated publication.

The child process computes without committing metadata. The supervisor locks its
live fenced lease, validates the Execution/AnalysisResult contracts, input/build/
method identities, complete comparison list, quality aggregation and recomputed
multiplicity families/confirmation reasons. In one transaction it completes the
job/run, inserts the quality report, writes final confirmation/warnings and appends
the completion audit. A report/audit failure rolls back all output; old/expired
attempts cannot publish reports over a later claim. At-least-once retry, heartbeats,
timeout/shutdown/lease recovery remain T2.4 semantics. Invalid payload/result is
terminal; transient handler failure can retry under the existing bounded policy.

Alembic 0005 adds a CHECK rejecting unsafe true confirmation flags and a trigger
rejecting ship decisions referencing incomplete, non-confirmatory or invalid runs.
Legacy unsafe confirmation flags are reset tofalse on upgrade; estimates are not
invented or deleted. The trigger is a minimum safety floor, not the complete
BR-01 guardrail/practical decision matrix. T2.10 adds that policy and strengthens
the SQL guard in Alembic 0006; analysis enqueue/poll does not itself record decisions.

A succeeded job means the workflow produced a report, not that every estimator is
available or that the experiment is valid. Inspect quality, comparison errors,
confirmation/reasons and method limitations before interpreting any result.

## Operational bounds and verification

- Up to 16 declared metrics/analysis entries and 8 arms; only mapped, explicit methods.
- Verified Arrow input: at most 1M rows, 128 columns, 10M cells, 128 MiB decoded; existing
  storage/file/string/row-group validation also applies. These are joint limits.
- At most 16 admitted pre-treatment covariates, 32 levels per categorical covariate;
  adjusted logistic at most 20000 rows/64 dummy columns. No automatic adjustment.
- Resampling work at most 20M (rows×resamples) per comparison; otherwise the estimate
  is unavailable with explicit error. Count/shape bounds do not prove OS memory safety.
- Eight queued/running jobs per owner, existing owner concurrency (default 1), 300-second
  hard worker deadline, three attempts, existing1-MiB result pipe/transaction cap.
  Oversized results fail explicitly; comparisons are never silently truncated.

Native parser/BLAS allocations, process memory, temporary disk and deployed latency
still require host sizing/deadlines at T2.19/T2.20. No benchmark or hosting guarantee
is claimed. Shared-object GC/account deletion/retention remain NFR-06 lifecycle work.

Synthetic tests compare every method with direct engine output at the unchanged
validation tolerances; EN/pt-BR regressions separate raw/adjusted interpretations.
Real runtime-role HTTP/worker/CLI cases verify ownership, snapshots/build mismatch,
critical-quality/ship blocking, bounded bodies/capacity, publication rollback,
fenced recovery and populated migration upgrade/downgrade. Exact commands/results
are recorded in [HANDOFF.md](../../HANDOFF.md). No real data or cloud account used.

T2.10 now supplies the lifecycle and decision policy described in
[experiments.md](experiments.md); archived experiments reject new enqueue requests.

T2.11 supplies [history, compare, exact replay and result exports](run-history.md).
Replay uses the same queue/worker path and refuses build or snapshot drift.

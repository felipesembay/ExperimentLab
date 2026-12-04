# Prospective power endpoints (T2.8)

Implements FR-PWR-01…07 using the existing
[power specification](../statistics/power-analysis.md) and `experimentlab.power`.
T2.1 is DONE. No statistical formula, numerical solver, seed or validation tolerance
was changed. HTTP adapters call an application service; only that service calls
the engine. No dependency or migration was added.

## Routes and access

All routes are POST under `/api/v1/power` and accept JSON:

| Path | Request | Result |
|---|---|---|
| `/two-proportions` | Historical baseline, positive MDE magnitude or planned sample size, chosen unknown | Sample size, prospective power or detectable effect |
| `/two-means` | Historical SDs, MDE or planned sample size, chosen unknown | Same choices, noncentral-t Welch default |
| `/multi-arm` | Nested typed design, treatment count, declared correction/allocation | Sample sizes for treatments vs shared control |
| `/duration` | Total units, daily new eligible units and exposure fraction | Days and full-week rounding |
| `/curve` | Typed design, curve kind and explicit bounded axis values | Points and full per-point calculation metadata |

These five exact POST paths are pure computation: visitors may use a T2.6 pre-auth
session without an account. Fetch `/api/v1/auth/csrf` first, send its cookie plus
allowed `Origin` and `X-CSRF-Token`; use `credentials: "include"` in the browser.
Signed-in users use their current session/CSRF. No route is exempt from IP/user
rate limits or CSRF/Origin checks. The allowlist does not include other paths or
mutating methods, and does not authorize uploads or workspace writes. Read-only
demo status remains intact. Security session/rate rows can change; no dataset,
plan, experiment, job, run or audit record is created by power calculations.

JSON bodies have a 16384-byte cap on actual streamed bytes, including requests
without Content-Length. Limits are applied after security checks and before JSON
parsing. Extra fields, string/bool representations of numeric inputs, NaN/Infinity,
ambiguous unknowns and unsupported combinations are rejected. Invalid/unreachable
numerical requests return generic RFC 9457 422 without echoing parameters or engine
exceptions; body limit gives 413, Origin/CSRF gives 403, rate limit gives 429 with
Retry-After. Auth/database configuration is still required for persistent security;
health/version remain independent of that configuration. Responses use no-store.

## Choosing the unknown

Two-arm request models use `solve_for: "n" | "power" | "mde"`, default `n`.

| solve_for | Required known values | Must be omitted | Default target |
|---|---|---|---|
| `n` | `mde` | `n_control` | `power=0.8` when omitted |
| `power` | `mde`, `n_control` | `power` | None: prospective power is calculated |
| `mde` | `n_control` | `mde` | `power=0.8` when omitted |

Example, binary sample sizing:

```json
{
  "solve_for": "n",
  "baseline": 0.10,
  "mde": {"type": "relative", "value": 0.05},
  "power": 0.8,
  "alpha": 0.05,
  "sidedness": "two-sided",
  "direction": "increase",
  "allocation_ratio": 1.0
}
```

For fixed planned size, set `solve_for=power`, omit `power`, and supply integer
`n_control`. For detectable effect, set `solve_for=mde`, omit `mde` and supply
`n_control`; the response includes the **absolute magnitude** and a relative
magnitude where a historical baseline permits it. Supplying the unknown is an
error rather than an ignored value. Null optional fields are treated as omitted.

MDE input is `{type: absolute|relative, value: positive magnitude}`. For proportions,
relative means a fraction of historical baseline, not percentage points. Implied
treatment probability must remain in (0,1). `direction` declares increase/decrease;
`sidedness` uses the engine's `two-sided`, `greater`, `less` contract. Greater must
pair with increase and less with decrease. A two-sided binary design still needs
the effect direction because the alternative's variance depends on treatment rate.
Defaults are two-sided/increase; one-sided decisions must be made prospectively.

Means requests require `sd_control`; `sd_treatment` defaults to it. SDs are historical
design assumptions, not estimated from an uploaded outcome by this endpoint.
Optional positive `baseline_mean` supports relative MDE and relative output;
it is required for a relative MDE. Absolute mean-difference planning needs no
baseline. Welch degrees of freedom are default. `equal_variances=true` explicitly
selects the engine's Student model and requires equal supplied SDs at this API
boundary. Sidedness/direction express the declared alternative; for the mean model,
power uses its symmetric positive effect magnitude.

## Response fidelity

Every calculation has `purpose: "prospective"`, `solve_for`, `direction` (null for
duration), installed `engine_version` and structured `result`. OpenAPI exposes
request/response schemas; no endpoint returns an unlabelled bare scalar.

For sample size, result is the unchanged engine `PowerResult`, including method,
alpha/per-comparison alpha, target power, MDE, per-arm/total sample size, design
effect/clusters, formula reference, assumptions and warnings. The target power is
not recomputed as achieved power after integer rounding.

For fixed-n power/MDE, result is `FixedDesignResult`: method, metric, sidedness,
direction, alpha, planned counts, allocation, power, absolute/relative MDE,
assumptions, warnings and formula reference. Power supports the closed interval
[0,1], including numerical saturation at 1; MDE mode reports the requested target.
Like the engine's inverse/power functions, treatment count is modeled as
`allocation_ratio * n_control`, which can be fractional. The response labels this
model approximation in assumptions. It is not an assertion that fractional people
can be enrolled. Sample-sizing functions separately ceil each treatment-arm count.

Rare-event (<10 expected successes/failures) and small-mean-sample (<30 per arm)
regime warnings are included for fixed designs using the documented engine regimes;
engine sizing warnings are retained unchanged. Normal-approximation binary power
ignores the negligible opposite tail under the alternative, as specified in the
engine; it is not presented as exact finite-sample power. Duration's full-week and
short-window warnings are retained; duration is a planning estimate, never a
stopping rule. There is no p-value/result-data input or retrospective power mode.

## Multi-arm and clusters

Multi-arm body:

```json
{
  "design": {
    "metric_type": "binary",
    "baseline": 0.10,
    "mde": {"type": "absolute", "value": 0.02}
  },
  "n_treatments": 3,
  "correction": "holm",
  "sqrt_m_allocation": true
}
```

`design` is a binary or continuous two-arm model and must solve for `n`. Correction
is Bonferroni or Holm; sizing uses the engine's alpha/m threshold (Holm's first-step
bound), not BH. The target is power for each treatment-vs-control comparison, not
a guarantee of jointly discovering every effect. All treatment arms have the same
planned effect/variance/allocation assumptions. `n_treatment` is **per treatment**;
`n_total` includes the shared control once plus m treatment arms.

Default allocation uses the design's nT/nC ratio. `sqrt_m_allocation=true` uses the
engine heuristic 1/sqrt(m) and appends an explicit heuristic warning; supplying a
nondefault ratio at the same time is rejected. This is not an exact Dunnett design
or a universal optimum.

A sample-sizing design can include:

```json
{"cluster": {"mean_cluster_size": 50.0, "icc": 0.05, "cv_cluster_size": 0.5}}
```

The service calls `apply_design_effect` after the engine's individual-level sizing;
counts, cluster counts, assumptions and few-cluster warning come from the engine.
Cluster correction is not supported for fixed-n power or inverse MDE, rather than
silently applying an individual-level solver. The eventual analysis must account
for clustering. These endpoints do not run a cluster-robust analysis.

## Curves

Design curves accept `kind: sample_size_vs_mde | power_vs_sample_size | power_vs_effect`,
`design` (with `metric_type: binary|continuous`) and `values` (1–50 axis values).
The design's solve_for must be n for the first kind and power for the other two.

For effect-axis curves, the MDE type in the base design selects absolute/relative
units and each value replaces its magnitude. For sample-size-axis curves, each
value replaces n_control and must be an integer count. All other design fields,
including sidedness, direction, SD asymmetry, allocation and sizing cluster options,
are preserved. Values retain input order and duplicates; the server never sorts or
drops invalid points. One invalid/unreachable point rejects the entire request.

Duration curve uses `kind: duration_vs_traffic`, a duration `design` and traffic
`values`. `curve` is the engine `CurveResult` shape with named axes/points; a parallel
`calculations` array preserves each point's full typed result and warnings. The
service composes the engine's scalar APIs, avoiding helper defaults that would
otherwise discard design options or regime warnings.

## Synchronous API limits

This HTTP support range is deliberately narrower than the unrestricted Python API;
it is not a change to statistical reference/Monte Carlo acceptance tolerances.

- Alpha: 1e-6…0.2; target power: 0.5…0.999; allocation ratio: 0.05…20.
- Planned n_control: integer 2…10000000; modeled treatment arm must have at least 2.
  Modeled/derived total units must not exceed 100000000, including cluster inflation.
- Positive SD/MDE/baseline-mean/traffic inputs: 1e-12…1e12; probabilities remain in (0,1).
  Binary declared absolute effect must be at least 1e-6 and imply valid probabilities.
- Mean sample sizing requires MDE/max(SDs)≥0.001; means with zero/negative historical
  baselines can still use absolute MDE by omitting baseline_mean. Fixed-n inverse
  calculations retain the engine solver without the sizing effect-ratio floor.
- Multi-arm treatments: 2…32; mean cluster size: 1…1000000; ICC: 0…1; cluster-size CV: 0…5.
- Forecast full-week days must not exceed 100000000; curves have at most 50 points,
  each subject to the same scalar support limits. Results are not clipped to fit.

These bounds cap request shape/design ranges, not OS CPU/memory or latency. Engine
numerical routines execute synchronously in FastAPI's worker threadpool. Process
sizing, request deadlines, deployed p95 measurements and host capacity remain
T2.19/T2.20 checks; no performance benchmark is claimed here.

## Verification

`apps/api/tests_db/test_power_http.py` compares real-session HTTP responses with
direct engine calls: both effect directions/one- and two-sided alternatives,
absolute/relative inputs, unequal allocation/SDs, all unknowns, Student/Welch,
multi-arm corrections/heuristic/clusters, all curve families and duration.
Floating reference comparisons use rtol 1e-10/atol 1e-12; unchanged sample/duration
contracts compare exactly. Also tested: invalid/unreachable/bounded inputs,
contradictory directions, full power saturation, warning retention, no business
persistence, visitor/signed-in access, POST-only allowlist, CSRF/Origin, actual
streamed bytes, rate rejection before engine execution, privacy and OpenAPI.

Run `TEST_DATABASE_URL=<disposable PostgreSQL admin URL> make check`.
Exact commands/results are recorded in [HANDOFF.md](../../HANDOFF.md).

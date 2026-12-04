# Experiments, plan versions and decisions

T2.10 implements FR-DES-01…04, FR-TRK-03 and BR-01/02. All endpoints below
require a session. Mutations use the existing Origin/CSRF checks and actual
streamed 16-KiB JSON budget (POST and PATCH). No dependencies were added.

## HTTP contract

Under `/api/v1/experiments`:

| Method and suffix | Behavior |
|---|---|
| POST (root) | Create experiment and initial plan atomically; body `{plan}` |
| GET (root) | Paginated owned experiments |
| GET `/{id}` | Experiment header and latest plan |
| PATCH `/{id}` | Rename header or set `archived`; body `{name?, archived?}` |
| DELETE `/{id}` | Delete only experiments without runs; otherwise 409, archive instead |
| GET `/{id}/plan-versions` | Paginated versions, descending version number |
| POST `/{id}/plan-versions` | Append draft with `{plan, change_reason}` |
| GET `/{id}/plan-versions/{number}` | Read a historical or current version |
| PATCH `/{id}/plan-versions/{number}` | Edit unused current draft; `{plan, change_reason, expected_hash}` |
| POST `/{id}/plan-versions/{number}/lock` | Lock unused current draft with `{expected_hash}` |
| GET `/{id}/plan-versions/{before}/diff/{after}` | Canonical hashes and JSON-pointer changes |
| GET `/{id}/audit` | Paginated lifecycle, run and decision audit events |
| GET `/{id}/runs/{run_id}/recommendation` | Versioned deterministic recommendation/evidence |
| POST `/{id}/decisions` | Append `{run_id, rationale, decision?}`; optional decision must match policy |
| GET `/{id}/decisions` | Paginated historical decisions |

Pagination uses limit 1…100 and nonnegative offset. Foreign and missing IDs
produce the same 404, including nested run/plan lookups. Names and reasons are
bounded and nonblank. Client ownership, status, hash, lock time and policy evidence
cannot be supplied as privileged fields.

## Version and transaction rules

Owner-row locking serializes lifecycle writes with analysis enqueue. New version
numbers are allocated inside the same transaction, with a mandatory reason.
Draft edits and locks require the caller's canonical SHA-256 `current_hash`; stale
hashes return 409. A repeated lock with the same hash is idempotent. Locked plans
retain content hash and server timestamp; the database also blocks their updates.
A draft already referenced by a run cannot be edited or retroactively locked.
Create a new version instead. This prevents claiming pre-registration after an
analysis. Locking does not prove the plan predates external observation of data.

Plan validation bounds arms/metrics and allows only currently executable explicit
methods, direct mapped metrics and declared multiplicity strategies. Locking adds
method/type/direction checks. Relative MDE requires a positive historical baseline;
guardrails require finite nonnegative absolute harm tolerances. The current
single-method plan contract cannot pre-register distinct methods per metric.
Unsupported mixed designs remain outside confirmation until the contract expands.

Diffs compare normalized plan objects. Dictionary keys use escaped JSON pointers;
arrays are reported as whole changes. Header renames do not modify plan contents.
Archived experiments reject new versions, locks, decisions and analysis enqueue.
Unarchiving restores draft/locked status from the latest plan. Existing runs and
historical decisions remain readable. Deletion preserves physical append-only
audit rows; the experiment audit endpoint requires a live owned experiment.

Each successful lifecycle mutation and its audit are committed together. Failed
validation, stale hashes and rejected decisions leave neither partial changes nor
partial audit entries. Audit access is scoped through the related owned entity;
runtime SQL cannot update/delete audit rows.

## Decision policy and database guard

See [decision-rules.md](../statistics/decision-rules.md) for the acceptance rules
and [analysis-runs.md](analysis-runs.md) for execution/confirmation provenance.
Policy `mvp-1.0` derives the recommendation from completed quality, the frozen
primary effect/interval versus planned MDE, declared family adjusted p-values and
all planned guardrail intervals/tolerances. User rationale cannot override it.
Synthetic classification is retained in evidence. Invalid quality gives
`invalid_experiment`; unsupported/non-confirmatory results give `inconclusive`.

Release decisions currently support two-arm additive z/Welch/Student estimands.
OR/rank/omnibus/resampling and multi-treatment practical decisions remain
inconclusive. Intervals are pointwise: guardrail clearance is not a formal joint
non-inferiority guarantee. Non-significance alone never establishes safety or no
effect. Financial impact and formal equivalence are later-phase scope.

A decision stores policy version and full recommendation evidence, linked to its
run/input hash. Creating a later plan makes new recommendations for older plans
inconclusive; existing decision records retain their historical evidence.
Alembic 0006 adds these columns with `legacy-unverified`/empty-object defaults for
older records and strengthens the existing ship trigger. It independently rejects
unsafe quality/confirmation, stale/unlocked plans, missing/mismatched evidence,
primary intervals below MDE and uncleared guardrails, including direct runtime
SQL writes. Downgrade restores the 0005 guard and removes the added columns.

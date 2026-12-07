# Durable jobs and worker (T2.4)

Implemented on 2026-12-04 per [ADR-0005](../decisions/ADR-0005-job-queue.md).
No Redis, Celery, new dependency or external service is required.

## Running locally

Apply migrations with the owner, then use a restricted runtime LOGIN belonging
to `experimentlab_app` for the worker (see [database.md](database.md)):

```bash
uv run alembic upgrade head
# Supply runtime DATABASE_URL for these commands, not owner credentials:
make worker
uv run --env-file .env python -m experimentlab_api.worker
uv run python -m experimentlab_api.worker --once
```

`--once` recovers stale jobs and processes at most one ready job. SIGINT/SIGTERM
stop polling and terminate the active calculation, requeuing if attempts remain.
Startup emits `worker_started`. No migration runs at startup. Database operational
errors are logged and retried; programming/schema/configuration errors propagate.

| Environment setting | Default | Constraint |
|---|---|---|
| `EXPERIMENTLAB_WORKER_POLL_SECONDS` | 1 | Positive, at most 60 |
| `EXPERIMENTLAB_WORKER_HEARTBEAT_SECONDS` | 5 | Positive, at most 60 |
| `EXPERIMENTLAB_WORKER_LEASE_SECONDS` | 30 | More than twice heartbeat, at most 300 |
| `EXPERIMENTLAB_WORKER_PER_OWNER_LIMIT` | 1 | 1–16; same policy on all workers |

Logs use job UUID, attempt and fixed failure codes. Payloads, results, handler
stdout/stderr and exception messages are omitted. Repository reads omit lease tokens.

## Queue protocol and guarantees

`JobQueue` is an interface; `PostgresJobQueue` implements short caller-owned
transactions. Methods take a connection and never commit the outer transaction.

- `enqueue`: explicit trusted actor, kind syntax, JSON object ≤ 64 KiB, timeout
  1–1800 seconds, attempt limit 1–10. Optional run insertion uses actor-scoped
  repositories and a savepoint so invalid parent references leave no orphan job.
  Queue assigns the job/run association; payload owner fields grant no authority.
- `claim`: `FOR UPDATE SKIP LOCKED` selects ready queued jobs. An owner-row lock
  followed by a fresh statement counting running jobs enforces the owner quota.
  READ COMMITTED is explicitly required. Claims increment attempts and assign a
  new UUID lease token, heartbeat/start and expiration; the linked run becomes
  running in the same transaction. Invalid cross-owner references are quarantined.
  Each poll examines at most 100 candidates; ordering is best effort by run-after,
  creation and ID, not strict global FIFO under concurrency/quotas.
- `heartbeat`: renews only a running, unexpired job/owner/token lease. It cannot
  revive expired attempts, extend the absolute calculation deadline or renew an
  inactive owner's claim.
- `complete`: fences/locks the live attempt and persists the linked run's JSON
  result (≤ 1 MiB) and succeeded job atomically. Standalone results are discarded;
  their durable output is job state. T2.9 analysis jobs validate/publish confirmation, quality reports and audit inside
  this same live fenced transaction.
- `fail`: only fixed `FailureCode` values may be stored. Retryable errors requeue
  with exponential delays 5, 10, 20… seconds, capped at 300. Attempt exhaustion,
  invalid payload/result/reference and unknown kind are terminal. Associated run
  status follows the job when accessible; other users' runs are never modified.
- `recover`: locks a bounded batch (default 100) of running jobs with expired
  lease, elapsed deadline or inactive owner and retries/fails them. No claim is
  durable before commit; after commit it survives process exit. Old tokens cannot
  publish over newer attempts. Attempts count claims, even crashes before execution.

There are no long DB transactions around calculation. A lost DB connection rolls
back the current transition; persisted leases allow recovery on availability.
Policy delay overrides are programmatic; the CLI uses the documented defaults.

## Handlers and ownership boundary

The trusted registry maps fixed kinds to module-level `Claim -> dict` callables.
Payloads never choose import paths, shell commands or Python expressions. The CLI handlers are `system.ping` (empty infrastructure payload) and
`analysis.run` (T2.9 quality/frequentist orchestration). See
[analysis-runs.md](analysis-runs.md) for requests, build provenance, result contracts
and publication validation.
Handlers validate input IDs through repositories using the claim's owner, not
payload identity. They compute without committing DB/external side effects;
publication is the supervisor's fenced transaction.

Calculation uses a fresh spawned process, no inherited SQLAlchemy connection/pool,
and bounded JSON pipe output. The supervisor heartbeats and terminates/kills the
task on timeout, shutdown or lease loss. POSIX process groups include ordinary
descendants. On Linux, `PR_SET_PDEATHSIG(SIGKILL)` plus a parent-PID check kills the
direct calculation after abrupt supervisor death. That flag is not inherited on
fork: handlers must not create unmanaged descendants or escape their task group.
The OS/container supervisor must reap orphans/zombies; non-Linux abrupt-death
cleanup requires OS supervision, while DB fencing still protects results.

Delivery is **at least once**, not exactly once. A crash before result commit may
repeat computation; handlers must be deterministic/idempotent and avoid unfenced
external effects. SIGKILL cannot commit cleanup: leases and retry limits recover it.

Global claim/recovery is a trusted background adapter, never an HTTP capability.
Enqueue and run updates retain T2.3 scoping. Generic job CRUD now allows run-after
updates only; execution state, attempts and leases belong to the queue.

## Migration and verification

Alembic `0003` adds lease token/expiration, a running-lease recovery index and a
state/lease consistency check. Existing manually running jobs/runs are requeued
with stale results/confirmation cleared instead of fabricating worker leases.
Downgrade removes these objects; it is not a production recovery mechanism.

`make check` / `make test-db` discover real PostgreSQL tests with independent
committed transactions under the runtime role: concurrent claims, locked rows and
owners, quotas, scheduling/backoff, stale tokens, atomic rollback, abrupt process
exit/SIGKILL/recovery, timeout, SIGTERM, safe logs and actual CLI execution.
Migration tests cover populated upgrades and upgrade/downgrade/re-upgrade parity.
All experiment fixtures are synthetic; no raw dataset or cloud resource is used.

Sources: [PostgreSQL locks](https://www.postgresql.org/docs/16/sql-select.html),
[Python multiprocessing](https://docs.python.org/3.12/library/multiprocessing.html),
[SQLAlchemy transactions](https://docs.sqlalchemy.org/en/20/core/connections.html),
[Linux parent-death signal](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html).

## T2.20 public process footprint

CLI handlers import numerical libraries only inside the spawned calculation
child. The long-lived queue supervisor keeps its existing SQL/heartbeat/deadline/
fencing responsibilities without a duplicate pandas/statsmodels runtime. This
followed an observed512MiB combined-container OOM; formulas/results are unchanged.
Demo-only transaction-locked global admission and workload caps, public process
supervision and the repeatable resource probe are documented in deployment.md.

The public supervisor additionally uses `--max-jobs 1`: publication revalidates
results in the parent, so handler-only lazy imports do not bound consecutive jobs.
The worker keeps polling while idle, exits after one completed claim and is
replaced without restarting the API. Native CLI default is unchanged. Unexpected
worker exits remain container failures; fencing/validation/retry limits remain
active. The sequential512MiB/0.1CPU probe requires first-attempt success and zero
OOM kills for both jobs. See the measured finding in curation.md/HANDOFF.md.

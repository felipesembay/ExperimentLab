# ADR-0005 — Postgres-backed job queue

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Analyses (bootstrap, permutation, simulations, profiling) can exceed request timeouts. Need async execution without adding paid/extra infrastructure.

## Options
| Option | Pros | Cons |
|---|---|---|
| FastAPI BackgroundTasks | zero infra | runs in API process, lost on restart, no retries |
| Celery/RQ + Redis | mature | extra service (Redis) to host and pay for |
| **Postgres `jobs` table + worker using `SELECT … FOR UPDATE SKIP LOCKED`** | one datastore, transactional with run rows, retries/timeouts simple | lower throughput (irrelevant at this scale) |

## Decision
Postgres job table + a single worker process (same image as API, different command). Job states: queued → running → succeeded/failed; attempts, `run_after`, heartbeat, timeout. Interface `JobQueue` lets us swap implementation later.

## Consequences
+ No Redis. + Jobs and results commit atomically. − Polling interval latency (~1 s); acceptable.

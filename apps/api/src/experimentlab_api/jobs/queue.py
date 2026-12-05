"""Short caller-owned transactions; only trusted workers may claim across owners."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.sql.elements import ColumnElement

from experimentlab_api.db import schema as s
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError


class FailureCode(StrEnum):
    HANDLER_FAILED = "handler_failed"
    HANDLER_CRASHED = "handler_crashed"
    INVALID_PAYLOAD = "invalid_payload"
    INVALID_RESULT = "invalid_result"
    INVALID_REFERENCE = "invalid_reference"
    UNKNOWN_KIND = "unknown_kind"
    TIMEOUT = "timeout"
    LEASE_EXPIRED = "lease_expired"
    WORKER_STOPPED = "worker_stopped"
    INACTIVE_OWNER = "inactive_owner"


@dataclass(frozen=True)
class Claim:
    id: UUID
    owner_id: UUID
    token: UUID
    kind: str
    payload: dict[str, Any]
    attempt: int
    timeout_seconds: int

    @classmethod
    def from_row(cls, row: RowMapping) -> Claim:
        return cls(
            row["id"],
            row["owner_id"],
            row["lease_token"],
            row["kind"],
            row["payload"],
            row["attempts"],
            row["timeout_seconds"],
        )


class JobQueue(Protocol):
    lease_seconds: float

    def enqueue(
        self,
        db: Connection,
        *,
        actor: Actor,
        kind: str,
        payload: dict[str, Any],
        timeout_seconds: int = 300,
        max_attempts: int = 3,
        run: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]: ...
    def claim(self, db: Connection) -> Claim | None: ...
    def heartbeat(self, db: Connection, claim: Claim) -> bool: ...
    def complete(self, db: Connection, claim: Claim, result: dict[str, Any]) -> bool: ...
    def fail(
        self, db: Connection, claim: Claim, code: FailureCode, *, retryable: bool = True
    ) -> bool: ...
    def recover(self, db: Connection, *, limit: int = 100) -> int: ...


def json_bytes(value: dict[str, Any], *, max_bytes: int) -> bytes:
    if not isinstance(value, dict):
        raise ValueError("Job data must be a JSON object")
    encoded = json.dumps(value, allow_nan=False).encode("utf-8")
    if len(encoded) > max_bytes:
        raise ValueError("Job JSON exceeds the configured byte limit")
    return encoded


def _active_owner() -> ColumnElement[bool]:
    return s.jobs.c.owner_id.in_(sa.select(s.users.c.id).where(s.users.c.deleted_at.is_(None)))


def _deadline() -> ColumnElement[Any]:
    return s.jobs.c.started_at + s.jobs.c.timeout_seconds * sa.literal(timedelta(seconds=1))


class PostgresJobQueue:
    """At-least-once attempts, fenced results, per-owner concurrency and backoff."""

    def __init__(
        self,
        *,
        lease_seconds: float = 30,
        per_owner_limit: int = 1,
        retry_base_seconds: float = 5,
        retry_max_seconds: float = 300,
    ) -> None:
        if not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("Lease must be finite and positive")
        if not 1 <= per_owner_limit <= 16:
            raise ValueError("Per-owner limit must be between 1 and 16")
        if (
            not math.isfinite(retry_base_seconds)
            or not math.isfinite(retry_max_seconds)
            or retry_base_seconds < 0
            or retry_max_seconds < retry_base_seconds
        ):
            raise ValueError("Retry intervals must be finite, ordered and nonnegative")
        self.lease_seconds = lease_seconds
        self.per_owner_limit = per_owner_limit
        self.retry_base_seconds = retry_base_seconds
        self.retry_max_seconds = retry_max_seconds

    def enqueue(
        self,
        db: Connection,
        *,
        actor: Actor,
        kind: str,
        payload: dict[str, Any],
        timeout_seconds: int = 300,
        max_attempts: int = 3,
        run: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        if re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", kind) is None:
            raise ValueError("Invalid job kind")
        if not 1 <= timeout_seconds <= 1800 or not 1 <= max_attempts <= 10:
            raise ValueError("Expected timeout 1..1800 seconds and attempts 1..10")
        json_bytes(payload, max_bytes=65536)
        if run is not None and "job_id" in run:
            raise ValueError("The queue assigns the job/run association")
        from experimentlab_api.demo import job_budget

        job_budget(db)
        repositories = Repositories(db, actor=actor)
        # Savepoint prevents a caught invalid run error from leaving an orphan job.
        with db.begin_nested():
            job = repositories.jobs.create(
                {
                    "kind": kind,
                    "payload": payload,
                    "timeout_seconds": timeout_seconds,
                    "max_attempts": max_attempts,
                }
            )
            if run is not None:
                repositories.runs.create({**run, "job_id": job["id"]})
        return job

    def claim(self, db: Connection) -> Claim | None:
        if db.get_isolation_level() != "READ COMMITTED":
            raise ValueError("Queue claims require READ COMMITTED isolation")
        excluded: list[UUID] = []
        for _ in range(100):
            row = (
                db.execute(
                    sa.select(s.jobs)
                    .where(
                        s.jobs.c.status == "queued",
                        s.jobs.c.run_after <= sa.func.clock_timestamp(),
                        _active_owner(),
                        s.jobs.c.owner_id.not_in(excluded),
                    )
                    .order_by(s.jobs.c.run_after, s.jobs.c.created_at, s.jobs.c.id)
                    .with_for_update(skip_locked=True)
                    .limit(1)
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            # Serialize owner claims, then use a NEW statement/snapshot for the count.
            owner = db.execute(
                sa.select(s.users.c.id)
                .where(s.users.c.id == row["owner_id"], s.users.c.deleted_at.is_(None))
                .with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if owner is None:
                excluded.append(row["owner_id"])
                continue
            running = db.execute(
                sa.select(sa.func.count())
                .select_from(s.jobs)
                .where(s.jobs.c.owner_id == owner, s.jobs.c.status == "running")
            ).scalar_one()
            if running >= self.per_owner_limit:
                excluded.append(owner)
                continue
            if row["attempts"] >= row["max_attempts"]:
                db.execute(
                    s.jobs.update()
                    .where(s.jobs.c.id == row["id"])
                    .values(
                        status="failed",
                        error=FailureCode.LEASE_EXPIRED.value,
                        finished_at=sa.func.clock_timestamp(),
                    )
                )
                self._sync_run(db, row["id"], owner, "failed")
                continue
            claimed = (
                db.execute(
                    s.jobs.update()
                    .where(s.jobs.c.id == row["id"])
                    .values(
                        status="running",
                        attempts=s.jobs.c.attempts + 1,
                        lease_token=uuid4(),
                        lease_expires_at=sa.func.clock_timestamp()
                        + timedelta(seconds=self.lease_seconds),
                        heartbeat_at=sa.func.clock_timestamp(),
                        started_at=sa.func.clock_timestamp(),
                        finished_at=None,
                        error=None,
                    )
                    .returning(*s.jobs.c)
                )
                .mappings()
                .one()
            )
            claim = Claim.from_row(claimed)
            if not self._sync_run(db, claim.id, owner, "running"):
                self.fail(db, claim, FailureCode.INVALID_REFERENCE, retryable=False)
                continue
            return claim
        return None

    def _fence(self, claim: Claim, *, live: bool = False) -> ColumnElement[bool]:
        terms = [
            s.jobs.c.id == claim.id,
            s.jobs.c.owner_id == claim.owner_id,
            s.jobs.c.lease_token == claim.token,
            s.jobs.c.status == "running",
        ]
        if live:
            terms += [
                s.jobs.c.lease_expires_at > sa.func.clock_timestamp(),
                _deadline() > sa.func.clock_timestamp(),
                _active_owner(),
            ]
        return sa.and_(*terms)

    def heartbeat(self, db: Connection, claim: Claim) -> bool:
        return (
            db.execute(
                s.jobs.update()
                .where(self._fence(claim, live=True))
                .values(
                    heartbeat_at=sa.func.clock_timestamp(),
                    lease_expires_at=sa.func.clock_timestamp()
                    + timedelta(seconds=self.lease_seconds),
                )
                .returning(s.jobs.c.id)
            ).scalar_one_or_none()
            is not None
        )

    def complete(self, db: Connection, claim: Claim, result: dict[str, Any]) -> bool:
        json_bytes(result, max_bytes=1048576)
        locked = db.execute(
            sa.select(s.jobs.c.id).where(self._fence(claim, live=True)).with_for_update()
        ).scalar_one_or_none()
        if locked is None:
            return False
        if not self._sync_run(db, claim.id, claim.owner_id, "succeeded", result=result):
            raise ResourceNotFoundError()
        if claim.kind == "analysis.run":
            from experimentlab_api.runs.publication import publish

            publish(db, claim, result)
        if claim.kind == "simulation.run":
            from experimentlab_api.simulations.service import publish as publish_simulation

            publish_simulation(db, claim, result)
        db.execute(
            s.jobs.update()
            .where(self._fence(claim))
            .values(
                status="succeeded",
                lease_token=None,
                lease_expires_at=None,
                finished_at=sa.func.clock_timestamp(),
                error=None,
            )
        )
        return True

    def fail(
        self, db: Connection, claim: Claim, code: FailureCode, *, retryable: bool = True
    ) -> bool:
        if not isinstance(code, FailureCode):
            raise TypeError("Only safe failure codes may be persisted")
        row = (
            db.execute(sa.select(s.jobs).where(self._fence(claim)).with_for_update())
            .mappings()
            .one_or_none()
        )
        if row is None:
            return False
        active = db.execute(
            sa.select(s.users.c.id).where(
                s.users.c.id == row["owner_id"], s.users.c.deleted_at.is_(None)
            )
        ).scalar_one_or_none()
        retry = retryable and active is not None and row["attempts"] < row["max_attempts"]
        status = "queued" if retry else "failed"
        if not self._sync_run(db, claim.id, claim.owner_id, status):
            status, retry = "failed", False
            code = (
                FailureCode.INVALID_REFERENCE if active is not None else FailureCode.INACTIVE_OWNER
            )
        delay = min(
            self.retry_max_seconds, self.retry_base_seconds * 2 ** min(row["attempts"] - 1, 20)
        )
        db.execute(
            s.jobs.update()
            .where(self._fence(claim))
            .values(
                status=status,
                error=code.value,
                lease_token=None,
                lease_expires_at=None,
                heartbeat_at=None,
                started_at=None if retry else row["started_at"],
                finished_at=None if retry else sa.func.clock_timestamp(),
                run_after=sa.func.clock_timestamp() + timedelta(seconds=delay),
            )
        )
        return True

    def recover(self, db: Connection, *, limit: int = 100) -> int:
        if not 1 <= limit <= 1000:
            raise ValueError("Recovery batch must be between 1 and 1000")
        rows = (
            db.execute(
                sa.select(
                    s.jobs,
                    sa.case(
                        (~_active_owner(), FailureCode.INACTIVE_OWNER.value),
                        (_deadline() <= sa.func.clock_timestamp(), FailureCode.TIMEOUT.value),
                        else_=FailureCode.LEASE_EXPIRED.value,
                    ).label("failure_code"),
                )
                .where(
                    s.jobs.c.status == "running",
                    sa.or_(
                        s.jobs.c.lease_expires_at <= sa.func.clock_timestamp(),
                        _deadline() <= sa.func.clock_timestamp(),
                        ~_active_owner(),
                    ),
                )
                .order_by(s.jobs.c.lease_expires_at)
                .with_for_update(skip_locked=True)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        for row in rows:
            code = FailureCode(row["failure_code"])
            self.fail(db, Claim.from_row(row), code, retryable=code != FailureCode.INACTIVE_OWNER)
        return len(rows)

    def _sync_run(
        self,
        db: Connection,
        job_id: UUID,
        owner: UUID,
        status: str,
        *,
        result: dict[str, Any] | None = None,
    ) -> bool:
        # Trusted scheduler lookup selects only an ID; actual access is actor-scoped.
        identifier = db.execute(
            sa.select(s.analysis_runs.c.id).where(s.analysis_runs.c.job_id == job_id)
        ).scalar_one_or_none()
        if identifier is None:
            return True
        repositories = Repositories(db, actor=Actor(owner))
        now = sa.func.clock_timestamp()
        values: dict[str, Any] = {"status": status, "confirmatory": False}
        if status == "running":
            values.update(started_at=now, finished_at=None, result=sa.null(), duration_ms=None)
        elif status == "queued":
            values.update(started_at=None, finished_at=None, result=sa.null(), duration_ms=None)
        else:
            values.update(
                finished_at=now,
                duration_ms=sa.func.greatest(
                    0,
                    sa.cast(
                        sa.extract("epoch", now - s.analysis_runs.c.started_at) * 1000,
                        sa.BigInteger,
                    ),
                ),
                result=result if result is not None else sa.null(),
            )
        try:
            repositories.runs.update(identifier, values)
        except ResourceNotFoundError:
            return False
        return True

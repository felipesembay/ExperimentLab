"""Standalone worker: python -m experimentlab_api.worker [--once]."""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import multiprocessing as mp
import os
import signal
import sys
import time
from collections.abc import Callable, Mapping
from multiprocessing.connection import Connection as PipeConnection
from multiprocessing.process import BaseProcess
from threading import Event
from typing import Any

import structlog
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.jobs import Claim, FailureCode, JobQueue, PostgresJobQueue
from experimentlab_api.jobs.errors import InvalidJobPayloadError, InvalidJobResultError
from experimentlab_api.jobs.queue import json_bytes
from experimentlab_api.logging import configure_logging
from experimentlab_api.repositories import ResourceNotFoundError
from experimentlab_api.settings import Settings

type Handler = Callable[[Claim], dict[str, Any]]


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EXPERIMENTLAB_WORKER_", frozen=True)
    poll_seconds: float = Field(default=1, gt=0, le=60, allow_inf_nan=False)
    heartbeat_seconds: float = Field(default=5, gt=0, le=60, allow_inf_nan=False)
    lease_seconds: float = Field(default=30, gt=0, le=300, allow_inf_nan=False)
    per_owner_limit: int = Field(default=1, ge=1, le=16)

    @model_validator(mode="after")
    def lease_covers_heartbeat(self) -> WorkerSettings:
        if self.heartbeat_seconds * 2 >= self.lease_seconds:
            raise ValueError("Lease must exceed twice the heartbeat interval")
        return self


def system_ping(claim: Claim) -> dict[str, Any]:
    """Infrastructure smoke handler; no statistical result or data access."""
    if claim.payload:
        raise InvalidJobPayloadError("system.ping requires an empty payload")
    return {"status": "ok"}


def _execute(handler: Handler, claim: Claim, pipe: PipeConnection, parent_pid: int) -> None:
    if sys.platform == "linux":
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [
            ctypes.c_int,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_ulong,
        ]
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:  # PR_SET_PDEATHSIG
            raise OSError(ctypes.get_errno(), "Cannot configure task parent-death signal")
        if os.getppid() != parent_pid:  # Close the race where the parent died before prctl.
            os.kill(os.getpid(), signal.SIGKILL)
    if os.name == "posix":
        os.setsid()
    # No payload, result, traceback, dataset row or handler print reaches parent logs.
    with (
        open(os.devnull, "w") as sink,
        contextlib.redirect_stdout(sink),
        contextlib.redirect_stderr(sink),
    ):
        message: dict[str, Any]
        try:
            try:
                result = handler(claim)
            except InvalidJobPayloadError:
                message = {"error": FailureCode.INVALID_PAYLOAD.value}
            except Exception:
                message = {"error": FailureCode.HANDLER_FAILED.value}
            else:
                try:
                    json_bytes(result, max_bytes=1048576)
                    message = {"result": result}
                except (ValueError, TypeError):
                    message = {"error": FailureCode.INVALID_RESULT.value}
            # Parent stopped/lost its lease: no output may be published.
            with contextlib.suppress(BrokenPipeError, OSError):
                pipe.send_bytes(json.dumps(message, allow_nan=False).encode("utf-8"))
        finally:
            pipe.close()


def _stop_process(process: BaseProcess) -> None:
    # Kill the task's process group on POSIX, including normal child subprocesses.
    if process.pid is None:
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if os.name == "posix":
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                if process.is_alive():
                    process.terminate() if sig == signal.SIGTERM else process.kill()
        elif process.is_alive():
            process.terminate() if sig == signal.SIGTERM else process.kill()
        process.join(timeout=1)
        # Still send SIGKILL to descendants that ignored SIGTERM, even if the
        # direct child exited already.


class Worker:
    def __init__(
        self,
        engine: Engine,
        handlers: Mapping[str, Handler],
        *,
        queue: JobQueue | None = None,
        settings: WorkerSettings | None = None,
    ) -> None:
        self.engine = engine
        self.settings = settings if settings is not None else WorkerSettings()
        self.queue: JobQueue = (
            queue
            if queue is not None
            else PostgresJobQueue(
                lease_seconds=self.settings.lease_seconds,
                per_owner_limit=self.settings.per_owner_limit,
            )
        )
        if self.settings.heartbeat_seconds * 2 >= self.queue.lease_seconds:
            raise ValueError("Queue lease must exceed twice the heartbeat interval")
        self.handlers = dict(handlers)  # Trusted registry: never import from user-supplied paths.

    def run_once(self, stop: Event | None = None) -> bool:
        stopping = stop if stop is not None else Event()
        if stopping.is_set():
            return False
        with self.engine.begin() as db:
            self.queue.recover(db)
            claim = self.queue.claim(db)
        if claim is None:
            return False
        logger = structlog.get_logger().bind(job_id=str(claim.id), attempt=claim.attempt)
        logger.info("job_started")
        handler = self.handlers.get(claim.kind)
        if handler is None:
            with self.engine.begin() as db:
                self.queue.fail(db, claim, FailureCode.UNKNOWN_KIND, retryable=False)
            logger.warning("job_failed", error_code=FailureCode.UNKNOWN_KIND.value)
            return True
        try:
            json_bytes(claim.payload, max_bytes=65536)
            if not 1 <= claim.timeout_seconds <= 1800:
                raise ValueError("Invalid stored job timeout")
        except (ValueError, TypeError):
            with self.engine.begin() as db:
                self.queue.fail(db, claim, FailureCode.INVALID_PAYLOAD, retryable=False)
            logger.warning("job_failed", error_code=FailureCode.INVALID_PAYLOAD.value)
            return True
        context = mp.get_context("spawn")  # Never inherit a live DB connection or engine pool.
        reader, writer = context.Pipe(duplex=False)
        process = context.Process(target=_execute, args=(handler, claim, writer, os.getpid()))
        code: FailureCode | None = None
        result: dict[str, Any] | None = None
        lost = False
        deadline = time.monotonic() + claim.timeout_seconds
        next_heartbeat = time.monotonic() + self.settings.heartbeat_seconds
        try:
            process.start()
            writer.close()
            while True:
                now = time.monotonic()
                if stopping.is_set():
                    code = FailureCode.WORKER_STOPPED
                    break
                if now >= deadline:
                    code = FailureCode.TIMEOUT
                    break
                if now >= next_heartbeat:
                    with self.engine.begin() as db:
                        live = self.queue.heartbeat(db, claim)
                    if not live:
                        lost = True
                        break
                    next_heartbeat = now + self.settings.heartbeat_seconds
                if reader.poll(min(0.1, max(0, deadline - now), max(0, next_heartbeat - now))):
                    try:
                        message = json.loads(reader.recv_bytes(maxlength=1048704))
                        if "error" in message:
                            code = FailureCode(message["error"])
                        else:
                            result = message["result"]
                            json_bytes(result, max_bytes=1048576)
                    except (EOFError, OSError):
                        code = FailureCode.HANDLER_CRASHED
                    except (ValueError, TypeError, KeyError):
                        code = FailureCode.INVALID_RESULT
                    break
                if not process.is_alive():
                    code = FailureCode.HANDLER_CRASHED
                    break
        except (OSError, TypeError):
            code = FailureCode.HANDLER_CRASHED
        finally:
            _stop_process(process)
            reader.close()
            writer.close()
            process.close()
        if lost:
            logger.warning("job_lease_lost")
            return True
        if code is None and result is not None:
            try:
                with self.engine.begin() as db:
                    completed = self.queue.complete(db, claim, result)
                if completed:
                    logger.info("job_succeeded")
                    return True
                # An expired lease cannot publish a result; recovery owns the next attempt.
                logger.warning("job_lease_lost")
                return True
            except ResourceNotFoundError:
                code = FailureCode.INVALID_REFERENCE
            except InvalidJobResultError:
                code = FailureCode.INVALID_RESULT
        code = code if code is not None else FailureCode.INVALID_RESULT
        with self.engine.begin() as db:
            self.queue.fail(
                db,
                claim,
                code,
                retryable=code
                not in {
                    FailureCode.INVALID_PAYLOAD,
                    FailureCode.INVALID_RESULT,
                    FailureCode.INVALID_REFERENCE,
                },
            )
        logger.warning("job_failed", error_code=code.value)
        return True

    def run_forever(self, stop: Event, *, max_jobs: int | None = None) -> None:
        if max_jobs is not None and max_jobs < 1:
            raise ValueError("max_jobs must be positive")
        completed = 0
        logger = structlog.get_logger()
        while not stop.is_set():
            try:
                worked = self.run_once(stop)
            except OperationalError:
                # The durable lease is recovered after DB availability returns.
                logger.error("worker_database_error")
                worked = False
            if worked:
                completed += 1
                if max_jobs is not None and completed >= max_jobs:
                    return
            else:
                stop.wait(self.settings.poll_seconds)


def deferred_analysis(claim: Claim) -> dict[str, Any]:
    """Load numerical libraries in the isolated child, not the queue supervisor."""
    from experimentlab_api.runs.handler import analysis_run

    return analysis_run(claim)


def deferred_simulation(claim: Claim) -> dict[str, Any]:
    """Keep Monte Carlo imports out of the long-lived supervisor process."""
    from experimentlab_api.simulations.service import simulation_run

    return simulation_run(claim)


def main() -> None:
    parser = argparse.ArgumentParser(description="ExperimentLab PostgreSQL worker")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Recover/claim/process at most one job")
    mode.add_argument("--max-jobs", type=int, help="Keep polling, then exit after this many claims")
    args = parser.parse_args()
    if args.max_jobs is not None and args.max_jobs < 1:
        parser.error("--max-jobs must be positive")
    configure_logging(Settings().log_level)
    settings = WorkerSettings()
    database = DatabaseSettings()
    engine = create_engine(
        database.database_url.get_secret_value(),
        isolation_level="READ COMMITTED",
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    stop = Event()

    def request_stop(signum: int, frame: Any) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        worker = Worker(
            engine,
            {
                "system.ping": system_ping,
                "analysis.run": deferred_analysis,
                "simulation.run": deferred_simulation,
            },
            settings=settings,
        )
        structlog.get_logger().info("worker_started")
        if args.once:
            worker.run_once(stop)
        else:
            worker.run_forever(stop, max_jobs=args.max_jobs)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

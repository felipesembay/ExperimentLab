"""Owner-scoped synthetic jobs and fenced publication in the existing jobs table."""

import math
from typing import Any
from uuid import UUID

from sqlalchemy.engine import Connection, Engine

from experimentlab_api.db import schema as s
from experimentlab_api.jobs import Claim, PostgresJobQueue
from experimentlab_api.jobs.errors import InvalidJobPayloadError, InvalidJobResultError
from experimentlab_api.jobs.queue import json_bytes
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.runs.provenance import digest, runtime
from experimentlab_api.runs.service import RunError
from experimentlab_api.simulations.compute import execute, scenario_parameters
from experimentlab_api.simulations.models import (
    REQUEST,
    SimulationOutput,
    SimulationRequest,
    SimulationView,
)


def inputs(payload: dict[str, Any]) -> SimulationRequest:
    if (
        set(payload) != {"schema_version", "request", "build", "input_hash"}
        or payload["schema_version"] != "1.0"
    ):
        raise ValueError("Invalid simulation payload")
    if payload["input_hash"] != digest({k: v for k, v in payload.items() if k != "input_hash"}):
        raise ValueError("Invalid simulation fingerprint")
    return REQUEST.validate_python(payload["request"])


def view(row: dict[str, Any]) -> SimulationView:
    payload = {k: v for k, v in row["payload"].items() if k != "output"}
    request = inputs(payload)
    output = row["payload"].get("output") if row["status"] == "succeeded" else None
    return SimulationView(
        id=row["id"],
        status=row["status"],
        parameters=request,
        input_hash=payload["input_hash"],
        result=output,
        error_code=row["error"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )


class SimulationService:
    def __init__(self, engine: Engine, git_sha: str | None) -> None:
        self.engine, self.git_sha = engine, git_sha

    def enqueue(self, actor: Actor, request: SimulationRequest) -> SimulationView:
        if actor.user_id is None or actor.read_only:
            raise ResourceNotFoundError()
        from experimentlab_api.demo import simulation_workload

        units = (
            request.n_per_arm * 2
            if request.scenario == "peeking"
            else request.n_control + request.n_treatment
        )
        simulation_workload(request.replications, units)
        try:
            build = runtime(self.git_sha)
        except (ValueError, OSError):
            raise RunError(503) from None
        payload = {
            "schema_version": "1.0",
            "request": request.model_dump(mode="json"),
            "build": build,
        }
        payload["input_hash"] = digest(payload)
        with self.engine.begin() as db:
            r = Repositories(db, actor=actor)
            r.users.lock_self()
            if r.jobs.count_pending() >= 8:
                raise RunError(429)
            job = PostgresJobQueue().enqueue(
                db,
                actor=actor,
                kind="simulation.run",
                payload=payload,
                timeout_seconds=300,
                max_attempts=1,
            )
            r.audit.create(
                {
                    "entity": "job",
                    "entity_id": job["id"],
                    "action": "simulation_queued",
                    "after": {"classification": "synthetic", "input_hash": payload["input_hash"]},
                }
            )
            return view(job)

    def get(self, actor: Actor, identifier: UUID) -> SimulationView:
        with self.engine.connect() as db:
            row = Repositories(db, actor=actor).jobs.get(identifier)
            if row["kind"] != "simulation.run":
                raise ResourceNotFoundError()
            return view(row)


def simulation_run(claim: Claim) -> dict[str, Any]:
    from experimentlab_api.settings import Settings

    try:
        request = inputs(claim.payload)
        if runtime(Settings().git_sha) != claim.payload["build"]:
            raise ValueError("Simulation build changed")
        output = execute(
            request,
            {
                **claim.payload["build"],
                "input_hash": claim.payload["input_hash"],
                "job_id": str(claim.id),
                "seed": request.seed,
            },
        )
        return output.model_dump(mode="json")
    except (ValueError, TypeError, KeyError, OSError):
        raise InvalidJobPayloadError() from None


def publish(db: Connection, claim: Claim, result: dict[str, Any]) -> None:
    try:
        request = inputs(claim.payload)
        parsed = SimulationOutput.model_validate(result)
        expected = {
            "binary": "binary_two_proportion_ztest",
            "continuous": f"continuous_{getattr(request, 'method', '')}",
            "peeking": "peeking_unadjusted_ztest",
        }[request.scenario]
        names = {
            "binary": ["rejection_rate", "ci_coverage", "bias", "rmse"],
            "continuous": ["rejection_rate", "ci_coverage", "bias"],
            "peeking": ["type_i_error_any_look", "type_i_error_final_only"],
        }[request.scenario]
        provenance = {
            **claim.payload["build"],
            "input_hash": claim.payload["input_hash"],
            "job_id": str(claim.id),
            "seed": request.seed,
        }
        if (
            parsed.parameters != request
            or parsed.provenance != provenance
            or not parsed.result.synthetic
            or parsed.result.scenario != expected
            or parsed.result.seed != request.seed
            or parsed.result.replications != request.replications
            or parsed.result.parameters != scenario_parameters(request)
            or [e.name for e in parsed.result.estimates] != names
        ):
            raise ValueError("Simulation result identity mismatch")
        for estimate in parsed.result.estimates:
            if any(
                v is not None and not math.isfinite(v)
                for v in (
                    estimate.estimate,
                    estimate.mc_standard_error,
                    estimate.target,
                    estimate.lower_band,
                    estimate.upper_band,
                )
            ):
                raise ValueError("Non-finite simulation estimate")
            if estimate.name not in {"bias", "rmse"} and not 0 <= estimate.estimate <= 1:
                raise ValueError("Invalid Monte Carlo rate")
            if estimate.name == "rmse" and estimate.estimate < 0:
                raise ValueError("Negative RMSE")
            if (estimate.lower_band is None) != (estimate.upper_band is None) or (
                estimate.lower_band is not None
                and estimate.upper_band is not None
                and estimate.lower_band > estimate.upper_band
            ):
                raise ValueError("Invalid Monte Carlo band")
        r = Repositories(db, actor=Actor(claim.owner_id))
        job = r.jobs.get(claim.id)
        if job["kind"] != "simulation.run" or job["payload"] != claim.payload:
            raise ValueError("Simulation payload changed")
        payload = {**claim.payload, "output": parsed.model_dump(mode="json")}
        json_bytes(payload, max_bytes=65536)
        db.execute(
            s.jobs.update()
            .where(s.jobs.c.id == claim.id, s.jobs.c.owner_id == claim.owner_id)
            .values(payload=payload)
        )
        r.audit.create(
            {
                "entity": "job",
                "entity_id": claim.id,
                "action": "simulation_completed",
                "after": {"classification": "synthetic", "input_hash": claim.payload["input_hash"]},
            }
        )
    except (ValueError, TypeError, KeyError, ResourceNotFoundError):
        raise InvalidJobResultError() from None

"""Owner-scoped history and side-by-side comparisons, without new inference."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.engine import Engine

from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.models import Contract, Execution, RunView
from experimentlab_api.runs.service import view

Status = Literal["queued", "running", "succeeded", "failed"]
RunType = Literal["quality", "frequentist"]


class HistoryEntry(Contract):
    id: UUID
    experiment_id: UUID
    plan_version_id: UUID
    dataset_version_id: UUID
    run_type: str
    method: str
    status: str
    seed: int | None
    classification: str
    confirmatory: bool
    created_at: datetime
    finished_at: datetime | None
    input_hash: str


class History(Contract):
    runs: list[HistoryEntry]
    limit: int
    offset: int


class RunComparison(Contract):
    runs: list[RunView]
    same_inputs: bool
    differing_inputs: list[str]
    exact_output_match: bool | None
    note: str = (
        "Side-by-side results; no new inference or independent replication is implied. "
        "Intervals remain pointwise. Equality excludes run IDs and computed timestamps."
    )


class ReplayRequest(Contract):
    """Exact replay accepts no overrides."""


def statistical_output(execution: Execution) -> dict[str, Any]:
    value = execution.model_dump(mode="json")
    value.pop("run_id")
    value["provenance"].pop("run_id", None)
    for comparison in value["comparisons"]:
        if comparison["result"]:
            comparison["result"]["provenance"].pop("computed_at", None)
            comparison["result"]["provenance"]["params"].pop("run_id", None)
    return value


class HistoryService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def list_runs(
        self,
        actor: Actor,
        *,
        experiment_id: UUID | None,
        status: Status | None,
        run_type: RunType | None,
        limit: int,
        offset: int,
    ) -> History:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            if experiment_id:
                r.experiments.get(experiment_id)
            rows = r.runs.history(
                experiment_id=experiment_id,
                status=status,
                run_type=run_type,
                limit=limit,
                offset=offset,
            )
            return History(
                runs=[
                    HistoryEntry.model_validate(
                        {
                            **{
                                k: row[k]
                                for k in HistoryEntry.model_fields
                                if k not in {"classification", "input_hash"}
                            },
                            "classification": row["params"]["classification"],
                            "input_hash": row["params"]["input_hash"],
                        }
                    )
                    for row in rows
                ],
                limit=limit,
                offset=offset,
            )

    def compare(self, actor: Actor, ids: list[UUID]) -> RunComparison:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            rows = [r.runs.get(identifier) for identifier in ids]
            views = [
                view(row, r.jobs.get(row["job_id"]) if row["job_id"] else None) for row in rows
            ]
            baseline = rows[0]["params"]
            differing = sorted(
                k
                for k in baseline
                if k != "input_hash"
                and any(row["params"].get(k) != baseline[k] for row in rows[1:])
            )
            same = not differing and all(
                row["params"]["input_hash"] == baseline["input_hash"] for row in rows
            )
            results = [
                statistical_output(v.result)
                for v in views
                if v.status == "succeeded" and v.result is not None
            ]
            equal = (
                all(value == results[0] for value in results[1:])
                if (same and len(results) == len(views))
                else None
            )
            return RunComparison(
                runs=views, same_inputs=same, differing_inputs=differing, exact_output_match=equal
            )

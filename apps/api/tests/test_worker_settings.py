"""Reject configurations that would lose heartbeats or disable polling bounds."""

import pytest
from pydantic import ValidationError

from experimentlab_api.jobs import PostgresJobQueue
from experimentlab_api.worker import WorkerSettings


@pytest.mark.parametrize(
    "values",
    [
        {"poll_seconds": 0},
        {"heartbeat_seconds": float("nan")},
        {"heartbeat_seconds": 2, "lease_seconds": 3},
        {"lease_seconds": float("inf")},
        {"per_owner_limit": 0},
    ],
)
def test_invalid_worker_settings(values: dict[str, float]) -> None:
    with pytest.raises(ValidationError):
        WorkerSettings(**values)


@pytest.mark.parametrize(
    "values",
    [
        {"lease_seconds": 0},
        {"per_owner_limit": 17},
        {"retry_base_seconds": -1},
        {"retry_base_seconds": 10, "retry_max_seconds": 5},
    ],
)
def test_invalid_queue_policy(values: dict[str, float]) -> None:
    with pytest.raises(ValueError, match=r"Lease|limit|Retry"):
        PostgresJobQueue(**values)

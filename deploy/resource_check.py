"""Explicit Docker memory probe with synthetic PostgreSQL inputs (not the normal gate).

PYTHONPATH=apps/api/tests_db uv run pytest -p conftest deploy/resource_check.py -s
Build experimentlab-demo:local from the current source first. TEST_DATABASE_URL
must refer to a disposable local PostgreSQL16 cluster, as for the regular DB tests.
This verifies the combined process model offline, not public TLS or S3 readiness.
"""

import io
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

import numpy as np
import pandas as pd
import pytest
import sqlalchemy as sa
from test_analysis_jobs import auth as auth
from test_analysis_jobs import auth_database as auth_database
from test_analysis_jobs import scenario as scenario
from test_analysis_jobs import seed

from experimentlab_api.datasets.models import UploadMetadata, UploadSettings
from experimentlab_api.datasets.service import DatasetService
from experimentlab_api.db import schema as s
from experimentlab_api.repositories import Repositories


def test_combined_api_worker_with_512_mib(scenario: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    # Match the real image build identity; no fabricated production commit.
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    monkeypatch.setenv("EXPERIMENTLAB_GIT_SHA", commit)
    parent = seed(scenario)
    rows = 100000
    frame = pd.DataFrame(
        {
            "id": np.arange(rows),
            "arm": np.repeat([0, 1], rows // 2),
            "outcome": (np.arange(rows) % 5 == 0).astype(int),
        }
    )
    dataset = DatasetService(scenario["engine"], scenario["storage"], UploadSettings()).upload(
        scenario["actor"],
        io.BytesIO(frame.to_csv(index=False).encode()),
        "synthetic-resource-check.csv",
        "text/csv",
        UploadMetadata(name="Synthetic resource check", classification="synthetic"),
    )
    with scenario["engine"].begin() as db:
        repositories = Repositories(db, actor=scenario["actor"])
        mapping = repositories.column_mappings.get(UUID(parent["mapping_id"]))
        mapping = repositories.column_mappings.create(
            {"dataset_version_id": dataset["version"]["id"], "mapping": mapping["mapping"]}
        )
    parent["dataset_version_id"] = str(dataset["version"]["id"])
    parent["mapping_id"] = str(mapping["id"])
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    name = f"experimentlab-demo-check-{uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory(prefix="experimentlab-demo-check-") as directory:
        root = Path(directory)
        root.chmod(0o755)
        objects = root / "objects"
        shutil.copytree(scenario["storage"].root, objects)
        for path in [objects, *objects.rglob("*")]:
            path.chmod(0o755 if path.is_dir() else 0o644)
        values = {
            "EXPERIMENTLAB_ENV": "local",
            "SESSION_COOKIE_SECURE": "false",
            "DATABASE_URL": os.environ["DATABASE_URL"],
            "SESSION_SECRET": "synthetic-session-secret-32-characters",
            "EXPERIMENTLAB_GIT_SHA": commit,
            "EXPERIMENTLAB_OBJECT_DIR": "/objects",
            "CORS_ALLOWED_ORIGINS": f"http://127.0.0.1:{port}",
            "PORT": str(port),
        }
        env_file = root / "synthetic.env"
        env_file.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
        env_file.chmod(0o600)
        started = False
        try:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--detach",
                    "--name",
                    name,
                    "--network",
                    "host",
                    "--memory",
                    "512m",
                    "--memory-swap",
                    "512m",
                    "--cpus",
                    "0.1",
                    "--env-file",
                    str(env_file),
                    "--volume",
                    f"{objects}:/objects:ro",
                    "experimentlab-demo:local",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            started = True
            api_origin = f"http://127.0.0.1:{port}"
            startup_deadline = time.monotonic() + 240
            while True:
                state = json.loads(
                    subprocess.check_output(
                        ["docker", "inspect", "--format", "{{json .State}}", name], text=True
                    )
                )
                assert state["Running"], state
                try:
                    with urlopen(api_origin + "/api/v1/health", timeout=3) as response:
                        assert response.status == 200
                    break
                except (OSError, URLError):
                    assert time.monotonic() < startup_deadline, "Actual API did not become ready"
                    time.sleep(2)
            # Enqueue through the actual image API so its Python/build provenance
            # matches its worker. Host and container Python patch versions may differ.
            cookie_name = scenario["app"].state.auth_service.settings.cookie_name
            cookie = scenario["client"].cookies.get(cookie_name)
            payload = {
                "run_type": "frequentist",
                **{k: v for k, v in parent.items() if k != "experiment"},
            }
            headers = {
                **scenario["headers"],
                "Origin": api_origin,
                "Cookie": f"experimentlab_session={cookie}",
                "Content-Type": "application/json",
            }
            # Sequential jobs exercise publication imports retained by the parent.
            for _ in range(2):
                with urlopen(
                    Request(
                        api_origin + f"/api/v1/experiments/{parent['experiment']}/runs",
                        data=json.dumps(payload).encode(),
                        headers=headers,
                        method="POST",
                    ),
                    timeout=25,
                ) as response:
                    assert response.status == 202
                    run_id = json.load(response)["id"]
                deadline = time.monotonic() + 330
                while time.monotonic() < deadline:
                    result = scenario["client"].get(f"/api/v1/runs/{run_id}").json()
                    if result["status"] in {"succeeded", "failed", "cancelled"}:
                        break
                    state = json.loads(
                        subprocess.check_output(
                            ["docker", "inspect", "--format", "{{json .State}}", name], text=True
                        )
                    )
                    assert state["Running"], state
                    time.sleep(2)
                assert result["status"] == "succeeded", result
            with scenario["engine"].connect() as db:
                attempts = (
                    db.execute(
                        sa.select(s.jobs.c.attempts).where(
                            s.jobs.c.owner_id == scenario["actor"].user_id
                        )
                    )
                    .scalars()
                    .all()
                )
                assert attempts == [1, 1], "Sequential jobs must succeed without recovered crashes"
            memory_events = subprocess.check_output(
                ["docker", "exec", name, "cat", "/sys/fs/cgroup/memory.events"], text=True
            )
            events = dict(line.split() for line in memory_events.splitlines())
            assert int(events["oom_kill"]) == 0
            state = json.loads(subprocess.check_output(["docker", "inspect", name], text=True))[0]
            assert state["State"]["Running"], state["State"]
            with urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=10) as response:
                assert response.status == 200
            peak = int(
                subprocess.check_output(
                    ["docker", "exec", name, "cat", "/sys/fs/cgroup/memory.peak"], text=True
                ).strip()
            )
            print(
                json.dumps(
                    {
                        "synthetic": True,
                        "rows": rows,
                        "limit_mib": 512,
                        "sequential_jobs": 2,
                        "oom_kills": int(events["oom_kill"]),
                        "cpus": 0.1,
                        "peak_bytes": peak,
                        "status": result["status"],
                        "error_code": result["error_code"],
                    }
                )
            )
            assert result["status"] == "succeeded", result
            assert result["result"]["provenance"]["classification"] == "synthetic"
            assert not state["State"]["OOMKilled"]
            assert peak < 512 * 1024 * 1024
        finally:
            if started:
                subprocess.run(
                    ["docker", "rm", "--force", name], check=True, stdout=subprocess.DEVNULL
                )

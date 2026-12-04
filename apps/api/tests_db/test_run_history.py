"""Synthetic real-worker replay, owner history, side-by-side comparison and attachments."""

import csv
import io
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from test_analysis_jobs import enqueue, seed, work
from test_analysis_jobs import scenario as scenario
from test_auth import account
from test_auth import auth as auth
from test_auth import auth_database as auth_database

from experimentlab_api.repositories import Repositories
from experimentlab_api.runs.models import Execution
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import RunError, RunService

ORIGIN = "https://synthetic.example.com"


def inputs(state: dict, method: str = "two_proportion_ztest", unit: str | None = None) -> dict:
    parent = seed(state, method=method, locked=False)
    with state["engine"].begin() as db:
        r = Repositories(db, actor=state["actor"])
        row = r.plan_versions.get(UUID(parent["plan_version_id"]))
        plan = row["plan"]
        if method in {"bootstrap_ci", "permutation_test"}:
            plan["primary_metric"]["type"] = "continuous"
        plan["primary_metric"]["unit"] = unit
        r.plan_versions.update(
            row["id"], {"plan": plan, "content_hash": digest(plan), "locked_at": datetime.now(UTC)}
        )
    return parent


@pytest.mark.parametrize("method", ["two_proportion_ztest", "bootstrap_ci", "permutation_test"])
def test_real_worker_exact_replay_and_comparison(scenario: dict, method: str) -> None:
    c, headers = scenario["client"], scenario["headers"]
    parent = inputs(scenario, method)
    first = enqueue(
        scenario,
        parent,
        seed=713,
        analyses=[
            {
                "metric_key": "outcome",
                "method": method,
                "n_resamples": 1000,
            }
        ],
    )
    assert first.status_code == 202, first.text
    source_id = first.json()["id"]
    assert c.post(f"/api/v1/runs/{source_id}/rerun", headers=headers).status_code == 409
    work(scenario)
    second = c.post(f"/api/v1/runs/{source_id}/rerun", headers=headers)
    assert second.status_code == 202, second.text
    replay_id = second.json()["id"]
    assert replay_id != source_id
    params = [("ids", source_id), ("ids", replay_id)]
    queued = c.get("/api/v1/runs/compare", params=params)
    assert queued.status_code == 200, queued.text
    assert queued.json()["same_inputs"] is True
    assert queued.json()["exact_output_match"] is None
    work(scenario)
    comparison = c.get("/api/v1/runs/compare", params=params).json()
    assert comparison["same_inputs"] is True
    assert comparison["exact_output_match"] is True, comparison
    assert comparison["differing_inputs"] == []
    assert [row["id"] for row in comparison["runs"]] == [source_id, replay_id]
    history = c.get(
        "/api/v1/runs", params={"experiment_id": parent["experiment"], "limit": 1}
    ).json()
    assert history["runs"][0]["id"] == replay_id
    assert history["runs"][0]["classification"] == "synthetic"
    assert c.get("/api/v1/runs", params={"status": "failed"}).json()["runs"] == []
    with scenario["engine"].connect() as db:
        r = Repositories(db, actor=scenario["actor"])
        original, replay = r.runs.get(UUID(source_id)), r.runs.get(UUID(replay_id))
        assert original["params"] == replay["params"]
        assert original["seed"] == replay["seed"] == 713
        audits = r.audit.for_experiment(UUID(parent["experiment"]), 100, 0)
        assert any(
            a["action"] == "rerun_queued" and a["after"]["source_run_id"] == source_id
            for a in audits
        )
    # A different seed is a different input, even for deterministic methods.
    third = enqueue(scenario, parent, seed=714)
    assert third.status_code == 202
    different = c.get(
        "/api/v1/runs/compare", params=[("ids", source_id), ("ids", third.json()["id"])]
    ).json()
    assert different["same_inputs"] is False
    assert "request" in different["differing_inputs"]
    assert different["exact_output_match"] is None


def test_exports_preserve_contract_and_protect_text(scenario: dict) -> None:
    c = scenario["client"]
    unit = '=HYPERLINK("https://synthetic.invalid") | <script>alert(1)</script>\n# injected'
    parent = inputs(scenario, unit=unit)
    response = enqueue(scenario, parent)
    identifier = response.json()["id"]
    assert c.get(f"/api/v1/runs/{identifier}/export").status_code == 409
    work(scenario)
    detail = c.get(f"/api/v1/runs/{identifier}").json()
    exported = c.get(f"/api/v1/runs/{identifier}/export", params={"format": "json"})
    assert exported.status_code == 200, exported.text
    assert exported.headers["cache-control"] == "no-store"
    assert exported.headers["x-content-type-options"] == "nosniff"
    assert str(identifier) in exported.headers["content-disposition"]
    payload = exported.json()
    assert payload["run"] == detail
    Execution.model_validate(payload["run"]["result"])
    assert payload["inputs"]["classification"] == "synthetic"
    assert payload["inputs"]["plan"]["primary_metric"]["unit"] == unit
    csv_response = c.get(f"/api/v1/runs/{identifier}/export?format=csv")
    records = list(csv.DictReader(io.StringIO(csv_response.content.decode("utf-8-sig"))))
    result = detail["result"]["comparisons"][0]["result"]
    assert records[0]["unit"] == "'" + unit
    assert records[0]["classification"] == "synthetic"
    assert float(records[0]["raw_p_value"]) == result["p_value"]
    assert float(records[0]["adjusted_p_value"]) == result["extra"]["adjusted_p_value"]
    markdown = c.get(f"/api/v1/runs/{identifier}/export?format=md").text
    assert "**synthetic**" in markdown
    assert "## Reproducibility" in markdown
    assert payload["inputs"]["input_hash"] in markdown
    assert "<script>" not in markdown
    assert "&lt;script&gt;" in markdown
    assert "\n# injected" not in markdown
    assert "raw_p_value" in markdown


def test_history_replay_export_isolation_and_input_guards(scenario: dict) -> None:
    c, headers = scenario["client"], scenario["headers"]
    parent = inputs(scenario)
    first = enqueue(scenario, parent)
    identifier = first.json()["id"]
    work(scenario)
    for body in ({"seed": 2}, {"owner_id": str(uuid4())}, {"analyses": []}):
        assert (
            c.post(f"/api/v1/runs/{identifier}/rerun", headers=headers, json=body).status_code
            == 422
        )
    assert c.post(f"/api/v1/runs/{identifier}/rerun", headers={"Origin": ORIGIN}).status_code == 403
    assert (
        c.post(
            f"/api/v1/runs/{identifier}/rerun", headers=headers, content=b" " * 16385
        ).status_code
        == 413
    )
    assert c.get("/api/v1/runs?limit=101").status_code == 422
    assert c.get("/api/v1/runs?status=invented").status_code == 422
    assert c.get("/api/v1/runs/compare", params=[("ids", identifier)]).status_code == 422
    assert c.get("/api/v1/runs/compare", params=[("ids", identifier)] * 2).status_code == 422
    assert c.get(f"/api/v1/runs/{identifier}/export?format=pdf").status_code == 422
    with TestClient(scenario["app"], base_url=ORIGIN) as other:
        assert other.get("/api/v1/runs").status_code == 401
        _, foreign_headers = account(other)
        assert other.get("/api/v1/runs").json()["runs"] == []
        assert (
            other.get(
                "/api/v1/runs/compare", params=[("ids", identifier), ("ids", str(uuid4()))]
            ).status_code
            == 404
        )
        for candidate in (identifier, str(uuid4())):
            assert other.get(f"/api/v1/runs/{candidate}/export").status_code == 404
            assert (
                other.post(f"/api/v1/runs/{candidate}/rerun", headers=foreign_headers).status_code
                == 404
            )
            assert c.get(
                "/api/v1/runs/compare", params=[("ids", identifier), ("ids", candidate)]
            ).status_code in {404, 422}
        assert (
            other.get("/api/v1/runs", params={"experiment_id": parent["experiment"]}).status_code
            == 404
        )
    with pytest.raises(RunError) as changed:
        RunService(scenario["engine"], "b" * 40).rerun(scenario["actor"], UUID(identifier))
    assert changed.value.status == 409
    assert len(c.get("/api/v1/runs").json()["runs"]) == 1
    c.patch(f"/api/v1/experiments/{parent['experiment']}", headers=headers, json={"archived": True})
    assert c.post(f"/api/v1/runs/{identifier}/rerun", headers=headers).status_code == 409

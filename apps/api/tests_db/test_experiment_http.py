"""Synthetic lifecycle, concurrent versioning, ownership, audit and real-worker decisions."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError
from test_analysis_jobs import scenario as scenario
from test_analysis_jobs import work
from test_auth import account
from test_auth import auth as auth
from test_auth import auth_database as auth_database

from experimentlab_api.experiments.models import NewPlan
from experimentlab_api.experiments.service import ExperimentService
from experimentlab_api.repositories import Repositories

ORIGIN = "https://synthetic.example.com"


def plan() -> dict:
    return {
        "name": "synthetic API plan",
        "hypothesis_null": "No difference",
        "hypothesis_alternative": "Difference",
        "arms": [
            {"key": "control", "name": "Synthetic control", "is_control": True, "allocation": 0.5},
            {"key": "treatment1", "name": "Synthetic treatment", "allocation": 0.5},
        ],
        "randomization_unit": "user",
        "analysis_unit": "user",
        "primary_metric": {
            "key": "outcome",
            "name": "Synthetic outcome",
            "type": "binary",
            "column": "outcome",
        },
        "mde": {"type": "absolute", "value": 0.02},
        "analysis_method": "two_proportion_ztest",
    }


def create(state: dict) -> dict:
    response = state["client"].post(
        "/api/v1/experiments", headers=state["headers"], json={"plan": plan()}
    )
    assert response.status_code == 201, response.text
    return response.json()


def locked(state: dict) -> tuple[str, dict]:
    data = create(state)
    identifier = data["experiment"]["id"]
    response = state["client"].post(
        f"/api/v1/experiments/{identifier}/plan-versions/1/lock",
        headers=state["headers"],
        json={"expected_hash": data["latest_plan"]["current_hash"]},
    )
    assert response.status_code == 200, response.text
    return identifier, response.json()


def test_create_patch_lock_new_version_diff_and_audit(scenario: dict) -> None:
    c, headers = scenario["client"], scenario["headers"]
    first = create(scenario)
    identifier = first["experiment"]["id"]
    base = f"/api/v1/experiments/{identifier}"
    assert identifier in c.get("/api/v1/experiments").text
    changed = {**plan(), "business_objective": "synthetic changed objective"}
    update = c.patch(
        base + "/plan-versions/1",
        headers=headers,
        json={
            "plan": changed,
            "change_reason": "synthetic draft review",
            "expected_hash": first["latest_plan"]["current_hash"],
        },
    )
    assert update.status_code == 200, update.text
    stale = c.post(
        base + "/plan-versions/1/lock",
        headers=headers,
        json={"expected_hash": first["latest_plan"]["current_hash"]},
    )
    assert stale.status_code == 409
    key = update.json()["current_hash"]
    locked_plan = c.post(
        base + "/plan-versions/1/lock", headers=headers, json={"expected_hash": key}
    )
    assert locked_plan.status_code == 200
    assert locked_plan.json()["content_hash"] == key
    assert locked_plan.json()["locked_at"] is not None
    # Repeating the same lock does not change timestamp/audit.
    assert (
        c.post(base + "/plan-versions/1/lock", headers=headers, json={"expected_hash": key}).json()
        == locked_plan.json()
    )
    assert (
        c.patch(
            base + "/plan-versions/1",
            headers=headers,
            json={"plan": plan(), "change_reason": "synthetic", "expected_hash": key},
        ).status_code
        == 409
    )
    newer = c.post(
        base + "/plan-versions",
        headers=headers,
        json={"plan": plan(), "change_reason": "synthetic new hypothesis version"},
    )
    assert newer.status_code == 201
    assert newer.json()["version"] == 2
    assert newer.json()["locked_at"] is None
    assert c.get(base + "/plan-versions/1").json() == locked_plan.json()
    diff = c.get(base + "/plan-versions/1/diff/2").json()
    assert any(change["path"] == "/business_objective" for change in diff["changes"])
    audit = c.get(base + "/audit").json()["events"]
    assert sum(e["action"] == "locked" for e in audit) == 1
    assert {e["action"] for e in audit} >= {"created", "draft_updated", "locked", "version_created"}
    assert [e["id"] for e in audit] == sorted(e["id"] for e in audit)


def test_concurrent_versions_are_serialized(scenario: dict) -> None:
    identifier = UUID(create(scenario)["experiment"]["id"])
    service = ExperimentService(scenario["engine"])
    body = NewPlan(plan=plan(), change_reason="synthetic concurrent version")
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(
            pool.map(lambda _: service.new_version(scenario["actor"], identifier, body), range(3))
        )
    assert sorted(row.version for row in rows) == [2, 3, 4]


def test_foreign_and_missing_nested_resources_are_404(scenario: dict) -> None:
    first = create(scenario)
    identifier = first["experiment"]["id"]
    with TestClient(scenario["app"], base_url=ORIGIN) as other:
        assert other.get(f"/api/v1/experiments/{identifier}").status_code == 401
        _, headers = account(other)
        for target in (identifier, str(uuid4())):
            base = f"/api/v1/experiments/{target}"
            for suffix in (
                "",
                "/plan-versions",
                "/plan-versions/1",
                "/plan-versions/1/diff/2",
                "/audit",
                "/decisions",
            ):
                assert other.get(base + suffix).status_code == 404
            assert (
                other.patch(base, headers=headers, json={"name": "synthetic forged"}).status_code
                == 404
            )
            assert other.delete(base, headers=headers).status_code == 404
            assert (
                other.post(
                    base + "/plan-versions",
                    headers=headers,
                    json={"plan": plan(), "change_reason": "synthetic"},
                ).status_code
                == 404
            )


@pytest.mark.parametrize(
    "change",
    [
        {"name": " "},
        {"alpha": 2.0},
        {"analysis_method": "auto"},
        {"mde": {"type": "absolute", "value": 0}},
        {"name": "synthetic\x00invalid"},
        {
            "guardrail_metrics": [
                {
                    "key": "g",
                    "name": "synthetic guard",
                    "type": "binary",
                    "column": "g",
                    "is_guardrail": True,
                }
            ]
        },
    ],
)
def test_invalid_plans_leave_no_partial_experiment(scenario: dict, change: dict) -> None:
    response = scenario["client"].post(
        "/api/v1/experiments", headers=scenario["headers"], json={"plan": {**plan(), **change}}
    )
    assert response.status_code == 422, response.text
    with scenario["engine"].connect() as db:
        assert Repositories(db, actor=scenario["actor"]).experiments.list_page() == []


def test_archive_delete_and_body_csrf_bounds(scenario: dict) -> None:
    c, headers = scenario["client"], scenario["headers"]
    first = create(scenario)
    base = f"/api/v1/experiments/{first['experiment']['id']}"
    assert c.patch(base, headers={"Origin": ORIGIN}, json={"name": "synthetic"}).status_code == 403
    assert (
        c.patch(
            base,
            headers={**headers, "Content-Type": "application/json"},
            content=iter([b" " * 16385]),
        ).status_code
        == 413
    )
    assert c.patch(base, headers=headers, json={"archived": True}).json()["status"] == "archived"
    assert (
        c.post(
            base + "/plan-versions",
            headers=headers,
            json={"plan": plan(), "change_reason": "synthetic"},
        ).status_code
        == 409
    )
    assert c.patch(base, headers=headers, json={"archived": False}).json()["status"] == "draft"
    assert c.delete(base, headers=headers).status_code == 204
    assert c.get(base).status_code == 404


def execute_flow(state: dict) -> tuple[str, str]:
    identifier, version = locked(state)
    csv = "id,arm,outcome\n" + "".join(
        f"{i},{int(i >= 100)},{int(i % 100 < (20 if i < 100 else 70))}\n" for i in range(200)
    )
    response = state["client"].post(
        "/api/v1/datasets/uploads",
        headers=state["headers"],
        files={"file": ("synthetic.csv", csv.encode(), "text/csv")},
        data={"name": "synthetic decision data", "classification": "synthetic"},
    )
    assert response.status_code == 201, response.text
    data = response.json()["version"]
    mapping = state["client"].put(
        f"/api/v1/dataset-versions/{data['id']}/mapping",
        headers=state["headers"],
        json={
            "user_id": "id",
            "treatment": "arm",
            "outcomes": ["outcome"],
            "treatment_labels": {"0": "control", "1": "treatment1"},
        },
    )
    assert mapping.status_code == 201
    response = state["client"].post(
        f"/api/v1/experiments/{identifier}/runs",
        headers=state["headers"],
        json={
            "run_type": "frequentist",
            "plan_version_id": version["id"],
            "dataset_version_id": data["id"],
            "mapping_id": mapping.json()["id"],
        },
    )
    assert response.status_code == 202, response.text
    work(state)
    return identifier, response.json()["id"]


def test_real_worker_recommendation_and_versioned_decision(scenario: dict) -> None:
    identifier, run_id = execute_flow(scenario)
    c, headers = scenario["client"], scenario["headers"]
    base = f"/api/v1/experiments/{identifier}"
    recommendation = c.get(base + f"/runs/{run_id}/recommendation")
    assert recommendation.status_code == 200, recommendation.text
    assert recommendation.json()["recommendation"] == "ship", recommendation.json()
    denied = c.post(
        base + "/decisions",
        headers=headers,
        json={"run_id": run_id, "decision": "inconclusive", "rationale": "synthetic mismatch"},
    )
    assert denied.status_code == 409
    result = c.post(
        base + "/decisions",
        headers=headers,
        json={"run_id": run_id, "decision": "ship", "rationale": "synthetic validated policy"},
    )
    assert result.status_code == 201, result.text
    assert result.json()["policy_version"] == "mvp-1.0"
    assert result.json()["evidence"]["classification"] == "synthetic"
    assert len(c.get(base + "/decisions").json()["decisions"]) == 1
    assert any(e["action"] == "recorded" for e in c.get(base + "/audit").json()["events"])
    assert c.delete(base, headers=headers).status_code == 409
    # A new draft supersedes the old plan for new recommendations; past decisions remain.
    assert (
        c.post(
            base + "/plan-versions",
            headers=headers,
            json={"plan": plan(), "change_reason": "synthetic changed design"},
        ).status_code
        == 201
    )
    assert c.get(base + f"/runs/{run_id}/recommendation").json()["recommendation"] == "inconclusive"
    with (
        scenario["engine"].begin() as db,
        pytest.raises(DBAPIError, match="Unsafe ship"),
        db.begin_nested(),
    ):
        Repositories(db, actor=scenario["actor"]).decisions.create(
            {
                "experiment_id": UUID(identifier),
                "run_id": UUID(run_id),
                "decision": "ship",
                "rationale": "synthetic forged",
                "policy_version": "mvp-1.0",
                "evidence": result.json()["evidence"],
            }
        )


def test_used_draft_cannot_be_edited_or_retroactively_locked(scenario: dict) -> None:
    from test_analysis_jobs import enqueue, seed

    row = seed(scenario, locked=False)
    assert enqueue(scenario, row).status_code == 202
    c, headers = scenario["client"], scenario["headers"]
    # Seed returns execution inputs; the version is resolved through the API.
    identifier = row["experiment"]
    base = f"/api/v1/experiments/{identifier}"
    version = c.get(base).json()["latest_plan"]
    before = c.get(base + "/audit").json()
    body = {"expected_hash": version["current_hash"]}
    assert c.post(base + "/plan-versions/1/lock", headers=headers, json=body).status_code == 409
    body.update({"plan": plan(), "change_reason": "synthetic late edit"})
    assert c.patch(base + "/plan-versions/1", headers=headers, json=body).status_code == 409
    assert c.get(base + "/audit").json() == before


def test_runtime_ship_guard_checks_numeric_primary_and_policy(scenario: dict) -> None:
    import copy

    import sqlalchemy as sa

    from experimentlab_api.db import schema as s

    identifier, run_id = execute_flow(scenario)
    c = scenario["client"]
    evidence = c.get(f"/api/v1/experiments/{identifier}/runs/{run_id}/recommendation").json()
    assert evidence["recommendation"] == "ship"
    with scenario["engine"].begin() as db:
        original = db.execute(
            sa.select(s.analysis_runs.c.result).where(s.analysis_runs.c.id == UUID(run_id))
        ).scalar_one()
        for mode in ("small_primary", "missing_guardrail", "wrong_policy"):
            with db.begin_nested():
                result = copy.deepcopy(original)
                if mode == "small_primary":
                    result["comparisons"][0]["result"]["confidence_interval"]["lower"] = 0.001
                if mode == "missing_guardrail":
                    # Alter the persisted snapshot in a savepoint to exercise SQL independently.
                    params = db.execute(
                        sa.select(s.analysis_runs.c.params).where(
                            s.analysis_runs.c.id == UUID(run_id)
                        )
                    ).scalar_one()
                    params["plan"]["guardrail_metrics"] = [
                        {"key": "safety", "direction": "increase", "tolerance": 0.01}
                    ]
                    db.execute(
                        s.analysis_runs.update()
                        .where(s.analysis_runs.c.id == UUID(run_id))
                        .values(params=params)
                    )
                db.execute(
                    s.analysis_runs.update()
                    .where(s.analysis_runs.c.id == UUID(run_id))
                    .values(result=result)
                )
                with pytest.raises(DBAPIError, match="Unsafe ship"), db.begin_nested():
                    Repositories(db, actor=scenario["actor"]).decisions.create(
                        {
                            "experiment_id": UUID(identifier),
                            "run_id": UUID(run_id),
                            "decision": "ship",
                            "rationale": "synthetic SQL guard probe",
                            "policy_version": "wrong" if mode == "wrong_policy" else "mvp-1.0",
                            "evidence": evidence,
                        }
                    )
                # Restore snapshot for the next independent probe.
                if mode == "missing_guardrail":
                    params["plan"]["guardrail_metrics"] = []
                    db.execute(
                        s.analysis_runs.update()
                        .where(s.analysis_runs.c.id == UUID(run_id))
                        .values(params=params)
                    )

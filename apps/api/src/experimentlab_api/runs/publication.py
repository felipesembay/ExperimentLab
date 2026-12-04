"""Validate and publish analysis output inside the supervisor's live fenced transaction."""

from typing import Any

from sqlalchemy.engine import Connection

from experimentlab.contracts import ExperimentPlan, QualityStatus
from experimentlab.quality.report import overall_status
from experimentlab_api.jobs import Claim
from experimentlab_api.jobs.errors import InvalidJobResultError
from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.compute import adjust_families, reasons
from experimentlab_api.runs.models import Execution, RunRequest
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import metric_specs


def publish(db: Connection, claim: Claim, result: dict[str, Any]) -> None:
    try:
        parsed = Execution.model_validate(result)
        if claim.payload != {"schema_version": "1.0"}:
            raise ValueError("Result belongs to another job")
        r = Repositories(db, actor=Actor(claim.owner_id))
        run = r.runs.get(parsed.run_id)
        params = run["params"]
        request = RunRequest.model_validate(params["request"])
        plan = ExperimentPlan.model_validate(params["plan"])
        r.plan_versions.get(run["plan_version_id"])
        if (
            run["job_id"] != claim.id
            or run["status"] != "succeeded"
            or parsed.run_type != run["run_type"]
            or parsed.classification != params["classification"]
            or parsed.provenance.get("input_hash") != params["input_hash"]
            or parsed.provenance.get("run_id") != str(run["id"])
            or params["input_hash"]
            != digest({k: v for k, v in params.items() if k != "input_hash"})
        ):
            raise ValueError("Result input identity mismatch")
        if overall_status(
            parsed.quality.checks
        ) != parsed.quality.overall_status or parsed.quality.blocks_confirmatory != (
            parsed.quality.overall_status == QualityStatus.INVALID
        ):
            raise ValueError("Quality status does not match its checks")
        identities = {
            "experiment_id": str(run["experiment_id"]),
            "plan_version_id": str(run["plan_version_id"]),
            "dataset_version_id": str(run["dataset_version_id"]),
            "mapping_id": str(run["mapping_id"]),
            "dataset_sha256": params["dataset_sha256"],
            "mapping_hash": params["mapping_hash"],
            "plan_hash": params["plan_hash"],
            "seed": run["seed"],
            **params["build"],
        }
        if any(parsed.provenance.get(key) != value for key, value in identities.items()):
            raise ValueError("Result provenance mismatch")
        metrics = metric_specs(plan)
        expected = [
            (a["metric_key"], metrics[a["metric_key"]][1], treatment)
            for a in params["analyses"]
            for treatment in (
                ["all_arms"]
                if a["method"] == "chi_square"
                else [arm.key for arm in plan.arms if not arm.is_control]
            )
        ]
        if [(c.metric_key, c.role, c.treatment) for c in parsed.comparisons] != expected:
            raise ValueError("Incomplete comparison family")
        if any((c.result is None) != (c.error is not None) for c in parsed.comparisons):
            raise ValueError("Invalid comparison outcome")
        expected_families = adjust_families(parsed.comparisons, plan, request.alpha or plan.alpha)
        if parsed.families != expected_families:
            raise ValueError("Comparison correction does not match the declared family")
        expected_methods = {
            a["metric_key"]: {
                "bootstrap_ci": "bootstrap_mean_difference",
                "permutation_test": "permutation_mean_difference",
                "chi_square": "chi_square_independence",
            }.get(a["method"], a["method"])
            for a in params["analyses"]
        }
        for comparison in parsed.comparisons:
            if comparison.result is not None and (
                comparison.result.method.id != expected_methods[comparison.metric_key]
                or comparison.result.provenance.engine_version != params["build"]["engine_version"]
                or comparison.result.provenance.seed != request.seed
            ):
                raise ValueError("Method or engine identity mismatch")
        derived = reasons(params, request, plan, parsed.quality, parsed.comparisons)
        if request.run_type == "frequentist" and not parsed.comparisons:
            derived.append("no_comparisons")
        if plan.mde.type.value == "relative" and (plan.baseline is None or plan.baseline <= 0):
            derived.append("historical_baseline_missing_for_relative_mde")
        if (
            parsed.confirmatory != (not derived)
            or tuple(derived) != parsed.not_confirmatory_reasons
        ):
            raise ValueError("Untrusted confirmation status")
        r.runs.update(
            parsed.run_id, {"confirmatory": not derived, "warnings": [*parsed.warnings, *derived]}
        )
        r.quality_reports.create(
            {
                "run_id": parsed.run_id,
                "overall_status": parsed.quality.overall_status.value,
                "checks": [c.model_dump(mode="json") for c in parsed.quality.checks],
            }
        )
        r.audit.create(
            {
                "entity": "run",
                "entity_id": parsed.run_id,
                "action": "completed",
                "after": {
                    "confirmatory": not derived,
                    "quality_status": parsed.quality.overall_status.value,
                },
            }
        )
    except (ValueError, TypeError, KeyError):
        raise InvalidJobResultError() from None

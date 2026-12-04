"""Bounded result attachments with spreadsheet and Markdown text protections."""

import csv
import html
import io
import json
import re
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.engine import Engine

from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.models import RunView
from experimentlab_api.runs.service import RunError, view

ExportFormat = Literal["json", "csv", "md"]
MAX_EXPORT_BYTES = 1024 * 1024
COLUMNS = (
    "analysis_label",
    "classification",
    "run_id",
    "quality",
    "confirmatory",
    "metric_key",
    "role",
    "treatment",
    "method",
    "estimand",
    "unit",
    "estimate",
    "ci_lower",
    "ci_upper",
    "ci_level",
    "raw_p_value",
    "adjusted_p_value",
    "practical_significance",
    "error",
    "warnings",
    "statistical_interpretation",
    "business_interpretation",
)


def spreadsheet(value: Any) -> Any:
    if isinstance(value, str) and (
        re.match(r"^[\s\ufeff\x00-\x1f\x7f]*[=+@-]", value) is not None
        or any(ord(c) < 32 or ord(c) == 127 for c in value)
    ):
        return "'" + value
    return value


def markdown(value: Any) -> str:
    if value is None:
        return "unavailable / unbounded"
    text = " ".join(str(value).split())
    return re.sub(r"([\\`*_{}\[\]()#+.!|])", r"\\\1", html.escape(text, quote=False))


def summaries(run: RunView, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    assert run.result is not None
    plan = snapshot["plan"]
    metrics = {
        m["key"]: m
        for m in [plan["primary_metric"], *plan["secondary_metrics"], *plan["guardrail_metrics"]]
    }
    base = {
        "analysis_label": "confirmatory" if run.confirmatory else "exploratory",
        "classification": run.classification,
        "run_id": str(run.id),
        "quality": run.result.quality.overall_status.value,
        "confirmatory": run.confirmatory,
    }
    rows = []
    for comparison in run.result.comparisons:
        result = comparison.result
        interval = result.confidence_interval if result else None
        interpretation = result.interpretation if result else None
        rows.append(
            {
                **base,
                "metric_key": comparison.metric_key,
                "role": comparison.role,
                "treatment": comparison.treatment,
                "method": result.method.id if result else None,
                "estimand": result.estimand if result else None,
                "unit": metrics[comparison.metric_key].get("unit"),
                "estimate": result.lift.absolute.estimate if result and result.lift else None,
                "ci_lower": interval.lower if interval else None,
                "ci_upper": interval.upper if interval else None,
                "ci_level": interval.level if interval else None,
                "raw_p_value": result.p_value if result else None,
                "adjusted_p_value": result.extra.get("adjusted_p_value") if result else None,
                "practical_significance": result.practical_significance.value if result else None,
                "error": comparison.error,
                "warnings": " | ".join(
                    (
                        *run.result.warnings,
                        *(result.warnings if result else ()),
                        *(result.limitations if result else ()),
                    )
                ),
                "statistical_interpretation": interpretation.statistical
                if interpretation
                else None,
                "business_interpretation": interpretation.business if interpretation else None,
            }
        )
    return rows or [base]


def render(run: RunView, snapshot: dict[str, Any], format: ExportFormat) -> bytes:
    assert run.result is not None
    rows = summaries(run, snapshot)
    if format == "json":
        value = json.dumps(
            {"schema_version": "1.0", "run": run.model_dump(mode="json"), "inputs": snapshot},
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    elif format == "csv":
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows({key: spreadsheet(row.get(key)) for key in COLUMNS} for row in rows)
        value = stream.getvalue().encode("utf-8-sig")
    else:
        lines = [
            f"# Analysis run {run.id}",
            "",
            f"Classification: **{run.classification}**. "
            f"Quality: **{run.result.quality.overall_status.value}**.",
            f"Analysis: **{'confirmatory' if run.confirmatory else 'exploratory'}**.",
            "",
            "Raw and adjusted p-values are distinct. Intervals are pointwise. "
            "Non-significance does not establish no effect or guardrail safety.",
            "",
            "## Quality checks",
            "",
        ]
        lines.extend(
            f"- {markdown(check.id)}: {markdown(check.status.value)} — {markdown(check.message)}"
            for check in run.result.quality.checks
        )
        lines.extend(
            [
                "",
                "## Comparisons",
                "",
                "| " + " | ".join(COLUMNS) + " |",
                "| " + " | ".join("---" for _ in COLUMNS) + " |",
            ]
        )
        lines.extend(
            "| " + " | ".join(markdown(row.get(k)) for k in COLUMNS) + " |" for row in rows
        )
        lines.extend(["", "## Confirmation limits", ""])
        lines.extend(f"- {markdown(reason)}" for reason in run.result.not_confirmatory_reasons)
        lines.extend(
            [
                "",
                "## Reproducibility",
                "",
                "```json",
                json.dumps(
                    {
                        "run_id": str(run.id),
                        "seed": run.seed,
                        "parameters": run.parameters.model_dump(mode="json"),
                        "analyses": [a.model_dump(mode="json") for a in run.analyses],
                        "input_hash": snapshot["input_hash"],
                        "plan_hash": snapshot["plan_hash"],
                        "mapping_hash": snapshot["mapping_hash"],
                        "dataset_sha256": snapshot["dataset_sha256"],
                        "build": snapshot["build"],
                    },
                    sort_keys=True,
                    indent=2,
                ),
                "```",
                "",
            ]
        )
        value = "\n".join(lines).encode()
    if len(value) > MAX_EXPORT_BYTES:
        raise RunError(413)
    return value


class ExportService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def export(self, actor: Actor, identifier: UUID, format: ExportFormat) -> bytes:
        with self.engine.connect() as db:
            r = Repositories(db, actor=actor)
            row = r.runs.get(identifier)
            if row["status"] != "succeeded" or row["result"] is None:
                raise RunError(409)
            run = view(row, r.jobs.get(row["job_id"]) if row["job_id"] else None)
            return render(run, row["params"], format)

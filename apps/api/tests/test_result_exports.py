"""Synthetic export text adversaries and exact statistical-output equality boundaries."""

import csv
import io
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st
from test_analysis_compute import synthetic_inputs

from experimentlab_api.runs.compute import execute
from experimentlab_api.runs.exports import MAX_EXPORT_BYTES, markdown, render, spreadsheet
from experimentlab_api.runs.history import statistical_output
from experimentlab_api.runs.models import RunView
from experimentlab_api.runs.service import RunError


@given(
    st.sampled_from(["=", "+", "-", "@"]),
    st.text(max_size=100),
    st.sampled_from(["", " ", "\t", "\r", "\n", "\ufeff", " \x00"]),
)
def test_csv_formula_prefixes_are_neutralized(operator: str, tail: str, prefix: str) -> None:
    value = prefix + operator + tail
    stream = io.StringIO(newline="")
    csv.writer(stream).writerow([spreadsheet(value)])
    assert next(csv.reader(io.StringIO(stream.getvalue())))[0] == "'" + value


def synthetic_run() -> tuple[RunView, dict]:
    row, data = synthetic_inputs()
    execution = execute(row, data)
    return RunView.model_validate(
        {
            **{k: v for k, v in row.items() if k != "params"},
            "classification": "synthetic",
            "parameters": row["params"]["request"],
            "analyses": row["params"]["analyses"],
            "job_id": uuid4(),
            "run_type": "frequentist",
            "method": "two_proportion_ztest",
            "seed": 42,
            "engine_version": "0.1.0",
            "git_sha": "a" * 40,
            "lock_hash": "b" * 64,
            "status": "succeeded",
            "confirmatory": execution.confirmatory,
            "warnings": [],
            "duration_ms": 1,
            "result": execution,
            "started_at": datetime.now(UTC),
            "finished_at": datetime.now(UTC),
            "created_at": datetime.now(UTC),
        }
    ), row["params"]


def test_export_preserves_negative_numbers_and_escapes_markdown() -> None:
    assert spreadsheet(-1.2) == -1.2
    assert spreadsheet("outcome") == "outcome"
    assert "<script>" not in markdown("<script> | [link](javascript:alert(1))\n# title")
    assert "\\|" in markdown("<script> | [link](javascript:alert(1))\n# title")
    assert markdown(None) == "unavailable / unbounded"


@pytest.mark.parametrize("format", ["json", "csv", "md"])
def test_export_size_limit_including_encoded_expansion(format: str) -> None:
    run, snapshot = synthetic_run()
    assert run.result is not None
    result = run.result.model_copy(update={"warnings": ("synthetic " + "a" * MAX_EXPORT_BYTES,)})
    oversized = run.model_copy(update={"result": result})
    with pytest.raises(RunError) as rejected:
        render(oversized, snapshot, format)
    assert rejected.value.status == 413


def test_exact_comparison_does_not_round_estimates_or_ignore_quality() -> None:
    run, _ = synthetic_run()
    assert run.result is not None
    execution = run.result
    other_id = uuid4()
    other = execution.model_copy(
        update={"run_id": other_id, "provenance": {**execution.provenance, "run_id": str(other_id)}}
    )
    assert statistical_output(other) == statistical_output(execution)
    changed_quality = execution.quality.model_copy(update={"summary": "synthetic changed report"})
    assert statistical_output(
        execution.model_copy(update={"quality": changed_quality})
    ) != statistical_output(execution)
    comparison = execution.comparisons[0]
    assert comparison.result is not None
    changed = comparison.result.model_copy(update={"p_value": comparison.result.p_value + 1e-14})
    changed_execution = execution.model_copy(
        update={"comparisons": (comparison.model_copy(update={"result": changed}),)}
    )
    assert statistical_output(changed_execution) != statistical_output(execution)


def test_quality_only_export_has_summary_without_invented_estimates() -> None:
    run, snapshot = synthetic_run()
    assert run.result is not None
    quality = run.result.model_copy(
        update={"comparisons": (), "run_type": "quality", "confirmatory": False}
    )
    run = run.model_copy(update={"result": quality, "run_type": "quality", "confirmatory": False})
    records = list(csv.DictReader(io.StringIO(render(run, snapshot, "csv").decode("utf-8-sig"))))
    assert len(records) == 1
    assert records[0]["classification"] == "synthetic"
    assert records[0]["analysis_label"] == "exploratory"
    assert records[0]["estimate"] == ""

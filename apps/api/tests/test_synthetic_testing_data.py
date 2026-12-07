"""User-requested testing data is synthetic, reproducible and upload-compatible."""

import hashlib
import json
import runpy
import zipfile
from pathlib import Path

from pandas.testing import assert_frame_equal

from experimentlab.contracts import CheckStatus, MetricType, QualityStatus, Severity
from experimentlab.quality import run_quality_checks
from experimentlab.quality.config import OutcomeSpec, QualityConfig
from experimentlab_api.datasets.conversion import convert
from experimentlab_api.datasets.models import UploadSettings

ROOT = Path(__file__).resolve().parents[3]
GENERATOR = runpy.run_path(str(ROOT / "scripts/generate_synthetic_data.py"))


def test_reproducible_synthetic_cases_and_declared_quality_defects() -> None:
    first = GENERATOR["make_frames"]()
    second = GENERATOR["make_frames"]()
    assert [len(frame) for frame in first.values()] == [5000, 4000, 1010]
    for name, frame in first.items():
        assert_frame_equal(frame, second[name])
        assert frame["classification"].eq("synthetic").all()
    assert first["synthetic_binary_ab"].user_id.is_unique
    assert first["synthetic_continuous_revenue"].revenue.ge(0).all()
    config = QualityConfig(
        treatment="treatment",
        arms=("control", "treatment"),
        control="control",
        user_id="user_id",
        outcomes=(OutcomeSpec("converted", MetricType.BINARY),),
        expected_allocation={"control": 0.5, "treatment": 0.5},
        randomization_unit="user",
        analysis_unit="user",
    )
    clean = run_quality_checks(first["synthetic_binary_ab"], config)
    assert not any(
        c.severity == Severity.CRITICAL and c.status == CheckStatus.FAIL for c in clean.checks
    )
    invalid = run_quality_checks(first["synthetic_quality_issues"], config)
    assert invalid.overall_status == QualityStatus.INVALID
    failed = {c.id for c in invalid.checks if c.status == CheckStatus.FAIL}
    assert {"DQ-01", "DQ-02", "DQ-04", "DQ-05", "DQ-07", "DQ-09"} <= failed


def test_all_six_files_round_trip_through_actual_upload_conversion(tmp_path: Path) -> None:
    expected = GENERATOR["export"](tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["classification"] == "synthetic"
    for name, entry in manifest["datasets"].items():
        for suffix, info in entry["files"].items():
            path = tmp_path / info["name"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == info["sha256"]
            with path.open("rb") as source:
                table, _ = convert(
                    source,
                    path.name,
                    "text/csv" if suffix == "csv" else "application/vnd.apache.parquet",
                    UploadSettings(),
                )
            assert table.num_rows == len(expected[name])
            assert table.column("classification").to_pylist() == ["synthetic"] * len(expected[name])
    loaded = runpy.run_path(str(tmp_path / "load_dataframes.py"))
    assert len(loaded["df_binary"]) == 5000
    assert len(loaded["df_continuous"]) == 4000
    assert len(loaded["df_quality"]) == 1010
    with zipfile.ZipFile(tmp_path / "synthetic_platform_tests.zip") as archive:
        assert len(archive.namelist()) == 9
        assert "load_dataframes.py" in archive.namelist()

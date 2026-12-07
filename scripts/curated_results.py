"""Recompute public CC0 full/sample summaries without publishing source rows."""

import io
import json
from pathlib import Path

import pyarrow.parquet as pq

from experimentlab.contracts import MetricType
from experimentlab.quality import run_quality_checks
from experimentlab.quality.config import OutcomeSpec, QualityConfig
from experimentlab.stats.proportions import BinaryArm, two_proportion_ztest
from experimentlab_api.curation.seed import artifacts


def main() -> None:
    reports = []
    for entry in artifacts(Path(".")):
        if entry.key not in {"marketing-full", "marketing-sample"}:
            continue
        frame = pq.read_table(io.BytesIO(entry.content)).to_pandas()
        config = QualityConfig(
            treatment="test_group",
            arms=("psa", "ad"),
            control="psa",
            user_id="user_id",
            outcomes=(OutcomeSpec("converted", MetricType.BINARY),),
            randomization_unit="user",
            analysis_unit="user",
        )
        quality = run_quality_checks(frame, config)
        counts = {
            label: {
                "n": int((frame.test_group == label).sum()),
                "successes": int(frame.loc[frame.test_group == label, "converted"].sum()),
            }
            for label in ["psa", "ad"]
        }
        result = two_proportion_ztest(
            BinaryArm("psa", **counts["psa"]), BinaryArm("ad", **counts["ad"]), ci_method="newcombe"
        )
        reports.append(
            {
                "dataset": entry.key,
                "classification": "experimental",
                "exploratory": True,
                "license": entry.license,
                "rows": len(frame),
                "counts": counts,
                "quality_status": quality.overall_status.value,
                "srm_status": next(c.status.value for c in quality.checks if c.id == "DQ-09"),
                "expected_allocation": None,
                "source_sha256": entry.provenance["source_sha256"],
                "sampling": entry.provenance["sampling"],
                "result": result.model_dump(mode="json"),
            }
        )
    path = Path("docs/reports/validation/curated-demo-2026-12-07.json")
    path.write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n")
    print("Verified aggregate summaries written; no raw observations exported.")


if __name__ == "__main__":
    main()

"""Export JSON Schemas of the engine contracts to docs/architecture/schemas/.

Usage: uv run python scripts/export_schemas.py
"""

import json
from pathlib import Path

from pydantic import BaseModel

from experimentlab import contracts

MODELS: tuple[type[BaseModel], ...] = (
    contracts.AnalysisResult,
    contracts.ExperimentPlan,
    contracts.PowerResult,
    contracts.DurationResult,
    contracts.QualityReport,
    contracts.SimulationResult,
)


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "docs" / "architecture" / "schemas"
    out.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        path = out / f"{model.__name__}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n")
        print(f"wrote {path.relative_to(out.parents[2])}")


if __name__ == "__main__":
    main()

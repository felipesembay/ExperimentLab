"""Create three reproducible, explicitly synthetic platform-testing dataframes.

No experimental evidence or personal data. Generated CSV/Parquet/archive files
belong under Git-ignored data/, never in the repository's tracked source tree.
"""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DESCRIPTIONS = {
    "synthetic_binary_ab": (
        "Balanced synthetic binary conversions; generating probabilities 0.10/0.13."
    ),
    "synthetic_continuous_revenue": (
        "Clean balanced synthetic continuous revenue; Gamma(shape=2, scale=15), "
        "treatment multiplier 1.08, rounded to cents."
    ),
    "synthetic_quality_issues": (
        "Deliberately invalid synthetic quality case: wrong allocation, duplicates, "
        "multiple assignment, missing ID/outcome, unknown arm and impossible binary value."
    ),
}


def make_frames(seed: int = 20261207) -> dict[str, pd.DataFrame]:
    if seed < 0:
        raise ValueError("Seed must be nonnegative")
    rng_binary, rng_revenue, rng_quality = [
        np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)
    ]
    arms = rng_binary.permutation(np.repeat(["control", "treatment"], 2500))
    binary = pd.DataFrame(
        {
            "user_id": [f"synthetic-binary-{i:05d}" for i in range(5000)],
            "treatment": arms,
            "converted": (rng_binary.random(5000) < np.where(arms == "control", 0.10, 0.13)).astype(
                "int8"
            ),
            "classification": "synthetic",
        }
    )
    arms = rng_revenue.permutation(np.repeat(["control", "treatment"], 2000))
    continuous = pd.DataFrame(
        {
            "user_id": [f"synthetic-revenue-{i:05d}" for i in range(4000)],
            "treatment": arms,
            "revenue": np.round(
                rng_revenue.gamma(2, 15, 4000) * np.where(arms == "control", 1.0, 1.08), 2
            ),
            "classification": "synthetic",
        }
    )
    arms = rng_quality.permutation(np.repeat(["control", "treatment"], 500))
    quality = pd.DataFrame(
        {
            "user_id": [f"synthetic-quality-{i:05d}" for i in range(1000)],
            "treatment": arms,
            "converted": (rng_quality.random(1000) < 0.10).astype(float),
            "classification": "synthetic",
        }
    )
    quality.loc[np.flatnonzero(arms == "control")[:300], "treatment"] = "treatment"
    control = quality.index[quality.treatment == "control"][:20]
    treatment = quality.index[quality.treatment == "treatment"][-20:]
    quality.loc[treatment, "user_id"] = quality.loc[control, "user_id"].to_numpy()
    quality.loc[0, "user_id"] = None
    quality.loc[5, "treatment"] = "unmapped"
    quality.loc[6, "converted"] = 2
    quality.loc[7, "converted"] = np.nan
    quality = pd.concat([quality, quality.iloc[100:110]], ignore_index=True)
    return dict(zip(DESCRIPTIONS, [binary, continuous, quality], strict=True))


def export(output: Path, seed: int = 20261207) -> dict[str, pd.DataFrame]:
    frames = make_frames(seed)
    output.mkdir(parents=True, exist_ok=True)
    manifest = {
        "classification": "synthetic",
        "source": "generated; not real experimental evidence",
        "license": "MIT",
        "seed": seed,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "datasets": {},
    }
    names = []
    for key, frame in frames.items():
        files = {}
        for suffix in ["csv", "parquet"]:
            path = output / (key + "." + suffix)
            if suffix == "csv":
                frame.to_csv(path, index=False)
            else:
                frame.to_parquet(path, index=False, compression="zstd")
            files[suffix] = {
                "name": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            names.append(path.name)
        manifest["datasets"][key] = {
            "classification": "synthetic",
            "rows": len(frame),
            "description": DESCRIPTIONS[key],
            "files": files,
            "mapping": {
                "user_id": "user_id",
                "treatment": "treatment",
                "treatment_labels": {"control": "control", "treatment": "treatment"},
                "outcomes": ["revenue" if "revenue" in frame else "converted"],
            },
        }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (
        output / "load_dataframes.py"
    ).write_text('''"""Three synthetic dataframes; not real experimental evidence."""
from pathlib import Path
import pandas as pd
root = Path(__file__).resolve().parent
df_binary = pd.read_parquet(root / "synthetic_binary_ab.parquet")
df_continuous = pd.read_parquet(root / "synthetic_continuous_revenue.parquet")
df_quality = pd.read_parquet(root / "synthetic_quality_issues.parquet")
for frame in (df_binary, df_continuous, df_quality):
    assert frame["classification"].eq("synthetic").all()
''')
    (output / "README.md").write_text(f"""# Synthetic platform test data

All three datasets are **synthetic**, generated with seed {seed}; they are not real
experimental evidence and contain no personal data. The generator's probabilities
and revenue multiplier are simulation inputs, not measured effects or guarantees
that a particular sample produces a significant result.

- `synthetic_binary_ab`: 5,000 rows, binary conversion, balanced control/treatment.
- `synthetic_continuous_revenue`: 4,000 rows, nonnegative continuous revenue.
- `synthetic_quality_issues`: 1,010 rows, deliberately invalid quality checks. Do
  not clean its defects away before testing the Data Quality page.

Import CSV or Parquet in a local platform workspace, explicitly choose the
**synthetic** classification, then map `user_id`, `treatment` and `converted`
(binary) or `revenue` (continuous). Treatment labels are control/treatment. For
the quality case declare the intended 50/50 allocation; its observed split was
intentionally corrupted. Unknown arm `unmapped` must remain unmapped so that the
quality check detects it. The public demo keeps uploads/registration closed.

In Python, run or import `load_dataframes.py` to get `df_binary`, `df_continuous`
and `df_quality`. CSV represents missing values as empty cells; Parquet preserves
types/nulls. `manifest.json` records mappings, classification and checksums.
""")
    names += ["README.md", "manifest.json", "load_dataframes.py"]
    with zipfile.ZipFile(
        output / "synthetic_platform_tests.zip", "w", zipfile.ZIP_DEFLATED
    ) as archive:
        for name in names:
            archive.write(output / name, name)
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic/platform-tests"))
    parser.add_argument("--seed", type=int, default=20261207)
    args = parser.parse_args()
    frames = export(args.output, args.seed)
    print(
        json.dumps(
            {
                "classification": "synthetic",
                "seed": args.seed,
                "rows": {key: len(frame) for key, frame in frames.items()},
                "output": str(args.output),
            }
        )
    )


if __name__ == "__main__":
    main()

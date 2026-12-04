"""Ingest a public dataset described by configs/datasets/<id>.yaml.

bronze: raw file copied unchanged to data/bronze/<id>/v<version>/<file> (+ sha256)
silver: snake_case columns, booleans as int8, declared artefact columns dropped;
        written to data/silver/<id>/v<version>.parquet (zstd). No rows are removed.
provenance: configs/datasets/<id>.ingested.json (committed; contains no data rows).

Usage: uv run --group pipelines python pipelines/ingestion/ingest_public.py <dataset_id>
Downloaded files are treated as untrusted data: they are only parsed by pandas.
"""

import argparse
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from experimentlab import __version__
from experimentlab.datasets import (
    load_manifest,
    sha256_file,
    standardize,
    verify_sha256,
    write_parquet,
)

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("EXPERIMENTLAB_DATA_DIR", ROOT / "data"))


def download(manifest_source_ref: str, file: str, cache: Path) -> Path:
    os.environ.setdefault("KAGGLEHUB_CACHE", str(cache))
    import kagglehub

    directory = Path(kagglehub.dataset_download(manifest_source_ref))
    path = directory / file
    if not path.is_file():
        raise FileNotFoundError(
            f"{file} not found in downloaded dataset: {sorted(p.name for p in directory.iterdir())}"
        )
    return path


def main(dataset_id: str) -> None:
    manifest_path = ROOT / "configs" / "datasets" / f"{dataset_id}.yaml"
    m = load_manifest(manifest_path)
    if m.ingestion_blocked_until_license_verified and not m.license_verified:
        sys.exit(f"{dataset_id}: ingestion blocked until license is verified")
    if m.source is None or m.source.type != "kaggle":
        sys.exit(f"{dataset_id}: only kaggle sources are supported by this script")
    version = m.source.version or 1
    raw = download(m.source.ref, m.source.file, DATA / "bronze" / "_kagglehub")
    bronze = DATA / "bronze" / m.id / f"v{version}" / m.source.file
    bronze.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(raw, bronze)
    raw_sha = sha256_file(bronze)
    if m.sha256:
        verify_sha256(bronze, m.sha256)
    df = pd.read_csv(bronze)
    silver_df, rename = standardize(df, m.drop_columns)
    silver = DATA / "silver" / m.id / f"v{version}.parquet"
    silver_sha = write_parquet(silver_df, silver)
    provenance = {
        "dataset_id": m.id,
        "obtained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": m.source.model_dump(),
        "license": m.license,
        "redistribution_allowed": m.redistribution_allowed,
        "bronze": {
            "path": str(bronze.relative_to(DATA)),
            "sha256": raw_sha,
            "bytes": bronze.stat().st_size,
            "rows": len(df),
        },
        "silver": {
            "path": str(silver.relative_to(DATA)),
            "sha256": silver_sha,
            "rows": len(silver_df),
            "columns": {c: str(t) for c, t in silver_df.dtypes.items()},
            "renamed_from": {v: k for k, v in rename.items() if k != v},
            "dropped_columns": m.drop_columns,
        },
        "engine_version": __version__,
        "classification": m.classification,
    }
    out = manifest_path.with_suffix(".ingested.json")
    out.write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: provenance[k] for k in ("dataset_id", "bronze", "silver")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset_id")
    main(parser.parse_args().dataset_id)

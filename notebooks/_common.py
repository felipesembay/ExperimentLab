"""Helpers shared by analysis notebooks: load silver data and verify provenance."""

import json
from pathlib import Path

import pandas as pd

from experimentlab.datasets import load_manifest, sha256_file

ROOT = Path(__file__).resolve().parents[1]


def load_silver(dataset_id: str) -> tuple[pd.DataFrame, dict[str, object]]:
    """Load the silver Parquet after verifying its checksum against the provenance file."""
    prov_path = ROOT / "configs" / "datasets" / f"{dataset_id}.ingested.json"
    if not prov_path.exists():
        raise FileNotFoundError(
            f"{dataset_id} not ingested: run "
            f"`uv run --group pipelines python pipelines/ingestion/ingest_public.py {dataset_id}`"
        )
    prov = json.loads(prov_path.read_text())
    silver = prov["silver"]
    path = ROOT / "data" / silver["path"]
    if sha256_file(path) != silver["sha256"]:
        raise ValueError(f"silver checksum mismatch for {dataset_id}; re-run ingestion")
    return pd.read_parquet(path), prov


def manifest(dataset_id: str):  # type: ignore[no-untyped-def]
    return load_manifest(ROOT / "configs" / "datasets" / f"{dataset_id}.yaml")


def show(result) -> None:  # type: ignore[no-untyped-def]
    """Print the key fields of an AnalysisResult (aggregates only)."""
    ci = result.confidence_interval
    print(f"method      : {result.method.name}")
    print(f"estimand    : {result.estimand}")
    for arm in result.arms:
        print(f"arm         : {arm.key:<10} n={arm.n:,} mean={arm.mean:.5g}")
    if result.statistic is not None:
        print(f"statistic   : {result.statistic.name} = {result.statistic.value:.4g}")
    if result.p_value is not None:
        print(f"p-value     : {result.p_value:.3g}")
    if ci is not None:
        print(f"CI ({ci.level:.0%})    : [{ci.lower}, {ci.upper}]  ({ci.method})")
    if result.effect_size is not None:
        print(f"effect size : {result.effect_size.name} = {result.effect_size.value:.4g}")
    for w in result.warnings:
        print(f"warning     : {w}")
    if result.interpretation is not None:
        print("\n" + result.interpretation.statistical)
        print("\nBusiness: " + (result.interpretation.business or ""))

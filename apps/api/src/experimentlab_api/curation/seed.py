"""Explicit, idempotent operator seeding; no raw data or secrets are distributed."""

import io
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import sqlalchemy as sa
from sqlalchemy.engine import Engine

from experimentlab.contracts import ExperimentPlan
from experimentlab.datasets.checksum import sha256_file
from experimentlab.datasets.manifest import load_manifest
from experimentlab_api.db import schema as s
from experimentlab_api.repositories import Actor, Repositories
from experimentlab_api.runs.models import RunRequest
from experimentlab_api.runs.provenance import digest
from experimentlab_api.runs.service import RunService
from experimentlab_api.storage import Classification, ObjectStorage

from .identity import CURATED_EMAIL, CURATED_OWNER_ID, CURATED_PASSWORD_DISABLED, stable_id

SAMPLE_SEED = 20261207


@dataclass(frozen=True)
class Artifact:
    key: str
    name: str
    classification: Classification
    license: str
    content: bytes
    mapping: dict[str, Any]
    provenance: dict[str, Any]


def parquet(frame: pd.DataFrame) -> bytes:
    target = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(frame, preserve_index=False), target, compression="zstd")
    return target.getvalue()


def artifacts(root: Path) -> list[Artifact]:
    """Allowlist only the approved source; validate every input before publication."""
    manifest = load_manifest(root / "configs/datasets/marketing_ab.yaml")
    if not (
        manifest.id == "marketing_ab"
        and manifest.license == "CC0-1.0"
        and manifest.license_verified
        and manifest.redistribution_allowed
        and manifest.classification == "experimental"
    ):
        raise ValueError("Marketing source is not approved for public redistribution")
    recorded = json.loads((root / "configs/datasets/marketing_ab.ingested.json").read_text())
    bronze = root / "data/bronze/marketing_ab/v1/marketing_AB.csv"
    silver = root / "data/silver/marketing_ab/v1.parquet"
    if (
        sha256_file(bronze) != manifest.sha256
        or sha256_file(bronze) != recorded["bronze"]["sha256"]
        or sha256_file(silver) != recorded["silver"]["sha256"]
    ):
        raise ValueError("Curated source checksum mismatch")
    frame = pd.read_parquet(silver)
    if len(frame) != manifest.row_count or len(frame) != recorded["silver"]["rows"]:
        raise ValueError("Curated source row-count mismatch")
    mapping = {
        "user_id": "user_id",
        "treatment": "test_group",
        "outcomes": ["converted"],
        "treatment_labels": {"psa": "control", "ad": "treatment"},
    }
    provenance = {
        "classification": "experimental",
        "source_urls": manifest.source_urls,
        "source_sha256": manifest.sha256,
        "silver_sha256": recorded["silver"]["sha256"],
        "source_rows": len(frame),
        "expected_allocation": None,
        "known_limitations": manifest.known_limitations,
        "license": manifest.license,
    }
    indices = np.sort(np.random.default_rng(SAMPLE_SEED).choice(len(frame), 100000, replace=False))
    result = [
        Artifact(
            "marketing-full",
            "Marketing A/B — full CC0 source (588,101 rows)",
            Classification.EXPERIMENTAL,
            "CC0-1.0",
            silver.read_bytes(),
            mapping,
            {**provenance, "sampling": None},
        ),
        Artifact(
            "marketing-sample",
            "Marketing A/B — seeded 100,000-row sample (CC0)",
            Classification.EXPERIMENTAL,
            "CC0-1.0",
            parquet(frame.iloc[indices]),
            mapping,
            {
                **provenance,
                "sampling": {
                    "seed": SAMPLE_SEED,
                    "rows": 100000,
                    "method": "PCG64 choice without replacement; sorted source row positions",
                    "numpy_version": np.__version__,
                },
            },
        ),
    ]
    result.append(reference_artifact())
    return result


def reference_artifact() -> Artifact:
    synthetic = pd.DataFrame(
        {
            "user_id": np.arange(400),
            "treatment": np.repeat(["control", "treatment"], 200),
            "converted": np.r_[np.ones(40), np.zeros(160), np.ones(55), np.zeros(145)],
            "classification": "synthetic",
        }
    )
    return Artifact(
        "synthetic-reference",
        "Synthetic binary reference — educational, not real evidence",
        Classification.SYNTHETIC,
        "MIT",
        parquet(synthetic),
        {
            "user_id": "user_id",
            "treatment": "treatment",
            "outcomes": ["converted"],
            "treatment_labels": {"control": "control", "treatment": "treatment"},
        },
        {
            "classification": "synthetic",
            "generator": "fixed binary teaching fixture v1",
            "expected_allocation": {"control": 0.5, "treatment": 0.5},
        },
    )


def ensure(db: sa.Connection, table: sa.Table, values: dict[str, Any]) -> None:
    existing = (
        db.execute(sa.select(table).where(table.c.id == values["id"])).mappings().one_or_none()
    )
    if existing is None:
        db.execute(table.insert().values(**values))
    elif any(existing[key] != value for key, value in values.items()):
        raise ValueError("Existing curated identity/content differs; refusing to overwrite")


def register(engine: Engine, storage: ObjectStorage, entries: list[Artifact]) -> dict[str, Any]:
    """Trusted operator SQL is required for ownerless public records; no HTTP bypass."""
    registered = []
    for entry in entries:
        stored = storage.put_parquet(io.BytesIO(entry.content), classification=entry.classification)
        table = pq.read_table(io.BytesIO(entry.content))
        registered.append((entry, stored, table))
    with engine.begin() as db:
        db.execute(sa.text("SELECT pg_advisory_xact_lock(1129665089)"))
        ensure(
            db,
            s.users,
            {
                "id": CURATED_OWNER_ID,
                "email": CURATED_EMAIL,
                "password_hash": CURATED_PASSWORD_DISABLED,
                "locale": "en",
            },
        )
        for entry, stored, table in registered:
            dataset_id, version_id = stable_id(entry.key), stable_id(entry.key + "/version/1")
            ensure(
                db,
                s.datasets,
                {
                    "id": dataset_id,
                    "owner_id": CURATED_OWNER_ID
                    if entry.classification == Classification.SYNTHETIC
                    else None,
                    "name": entry.name,
                    "source": "synthetic"
                    if entry.classification == Classification.SYNTHETIC
                    else "public",
                    "classification": entry.classification.value,
                    "license": entry.license,
                },
            )
            ensure(
                db,
                s.dataset_versions,
                {
                    "id": version_id,
                    "dataset_id": dataset_id,
                    "version": 1,
                    "format": "parquet",
                    "storage_uri": stored.storage_uri,
                    "sha256": stored.reference.sha256,
                    "row_count": table.num_rows,
                    "schema": {field.name: str(field.type) for field in table.schema},
                    "provenance": {"curation_version": 1, **entry.provenance},
                },
            )
            ensure(
                db,
                s.column_mappings,
                {
                    "id": stable_id(entry.key + "/mapping/1"),
                    "dataset_version_id": version_id,
                    "mapping": entry.mapping,
                },
            )
            prior_audit = db.execute(
                sa.select(s.audit_log.c.id).where(
                    s.audit_log.c.actor_id == CURATED_OWNER_ID,
                    s.audit_log.c.entity == "dataset",
                    s.audit_log.c.entity_id == dataset_id,
                    s.audit_log.c.action == "curated_seed",
                )
            ).first()
            if prior_audit is None:
                db.execute(
                    s.audit_log.insert().values(
                        actor_id=CURATED_OWNER_ID,
                        entity="dataset",
                        entity_id=dataset_id,
                        action="curated_seed",
                        after={
                            "classification": entry.classification.value,
                            "sha256": stored.reference.sha256,
                            "curation_version": 1,
                        },
                    )
                )
        experiment_id, plan_id = stable_id("synthetic-experiment"), stable_id("synthetic-plan/1")
        ensure(
            db,
            s.experiments,
            {
                "id": experiment_id,
                "owner_id": CURATED_OWNER_ID,
                "name": "Synthetic binary reference — exploratory teaching example",
            },
        )
        plan = ExperimentPlan.model_validate(
            {
                "name": "Synthetic binary reference (educational)",
                "hypothesis_null": "Equal synthetic conversion probabilities",
                "hypothesis_alternative": "Different synthetic conversion probabilities",
                "arms": [
                    {"key": "control", "name": "Control", "is_control": True, "allocation": 0.5},
                    {
                        "key": "treatment",
                        "name": "Treatment",
                        "is_control": False,
                        "allocation": 0.5,
                    },
                ],
                "randomization_unit": "user",
                "analysis_unit": "user",
                "primary_metric": {
                    "key": "converted",
                    "name": "Synthetic conversion",
                    "type": "binary",
                    "column": "converted",
                },
                "mde": {"type": "absolute", "value": 0.03},
                "analysis_method": "two_proportion_ztest",
            }
        ).model_dump(mode="json")
        # Stable lock timestamp makes repeated seed validation deterministic.
        ensure(
            db,
            s.plan_versions,
            {
                "id": plan_id,
                "experiment_id": experiment_id,
                "version": 1,
                "plan": plan,
                "content_hash": digest(plan),
                "locked_at": datetime(2026, 12, 7, tzinfo=UTC),
            },
        )
    return {
        "owner_id": str(CURATED_OWNER_ID),
        "experiment_id": str(experiment_id),
        "plan_id": str(plan_id),
        "dataset_ids": [str(stable_id(e.key)) for e in entries],
    }


def enqueue_example(engine: Engine, git_sha: str, run_type: str) -> dict[str, Any]:
    actor = Actor(CURATED_OWNER_ID)
    with engine.begin() as db:
        db.execute(sa.text("SELECT pg_advisory_xact_lock(1129665090)"))
        rows = Repositories(db, actor=actor).runs.history(
            experiment_id=stable_id("synthetic-experiment"),
            status=None,
            run_type=run_type,
            limit=1,
            offset=0,
        )
        service = RunService(engine, git_sha)
        if rows:
            run = service.get(actor, rows[0]["id"])
            if run.status == "failed":
                raise ValueError("Curated example failed; operator review required before retry")
        else:
            run = service.enqueue(
                actor,
                stable_id("synthetic-experiment"),
                RunRequest.model_validate(
                    {
                        "run_type": run_type,
                        "plan_version_id": stable_id("synthetic-plan/1"),
                        "dataset_version_id": stable_id("synthetic-reference/version/1"),
                        "mapping_id": stable_id("synthetic-reference/mapping/1"),
                        "confirmatory_requested": False,
                        "locale": "en",
                        "seed": 0,
                    }
                ),
            )
        return {"run_id": str(run.id), "run_type": run_type, "status": run.status}

"""Spawn-safe handler: reauthorize inputs, verify build/content, compute without commits."""

import json
from typing import Any, cast

from sqlalchemy import create_engine

from experimentlab_api.datasets.conversion import DatasetError, read_parquet
from experimentlab_api.datasets.models import UploadSettings
from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.jobs import Claim
from experimentlab_api.jobs.errors import InvalidJobPayloadError
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.runs.compute import execute
from experimentlab_api.runs.provenance import digest, runtime
from experimentlab_api.settings import Settings
from experimentlab_api.storage import Classification, ParquetRef
from experimentlab_api.storage.settings import build_storage


def analysis_run(claim: Claim) -> dict[str, Any]:
    engine = create_engine(
        DatabaseSettings().database_url.get_secret_value(),
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        if claim.payload != {"schema_version": "1.0"}:
            raise InvalidJobPayloadError()
        with engine.connect() as db:
            r = Repositories(db, actor=Actor(claim.owner_id))
            candidates = r.runs.list_page(filters={"job_id": claim.id}, limit=1)
            if not candidates:
                raise InvalidJobPayloadError()
            run = candidates[0]
            if run["job_id"] != claim.id or run["status"] != "running":
                raise InvalidJobPayloadError()
            version = r.dataset_versions.get(run["dataset_version_id"])
            mapping = r.column_mappings.get(run["mapping_id"])
            dataset = r.datasets.get(version["dataset_id"])
            r.plan_versions.get(run["plan_version_id"])
        params = run["params"]
        if params["input_hash"] != digest({k: v for k, v in params.items() if k != "input_hash"}):
            raise InvalidJobPayloadError()
        if (
            version["sha256"] != params["dataset_sha256"]
            or digest(mapping["mapping"]) != params["mapping_hash"]
            or dataset["classification"] != params["classification"]
            or digest(params["plan"]) != params["plan_hash"]
        ):
            raise InvalidJobPayloadError()
        if runtime(Settings().git_sha) != params["build"]:
            raise InvalidJobPayloadError()
        reference = ParquetRef(version["sha256"], Classification(dataset["classification"]))
        storage = build_storage()
        limits = UploadSettings(
            max_mb=128,
            max_rows=1000000,
            max_columns=128,
            max_cells=10000000,
            max_decoded_bytes=128 * 1024 * 1024,
        )
        with storage.open_parquet(reference) as source:
            table, _ = read_parquet(source, limits)
            if (
                table.num_rows != version["row_count"]
                or {f.name: str(f.type) for f in table.schema} != version["schema"]
            ):
                raise InvalidJobPayloadError()
            frame = table.to_pandas(use_threads=False)
        return cast(dict[str, Any], json.loads(execute(run, frame).model_dump_json()))
    except (ValueError, TypeError, KeyError, ResourceNotFoundError, DatasetError):
        raise InvalidJobPayloadError() from None
    finally:
        engine.dispose()

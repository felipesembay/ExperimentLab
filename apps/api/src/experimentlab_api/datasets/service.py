"""Dataset use cases: object publication plus atomic actor-scoped metadata/audit."""

from tempfile import TemporaryFile
from typing import Any, BinaryIO
from uuid import UUID

import pyarrow.parquet as pq
from sqlalchemy.engine import Engine

from experimentlab_api.datasets.conversion import DatasetError, convert, display_cell
from experimentlab_api.datasets.models import ColumnMapping, UploadMetadata, UploadSettings
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.storage import Classification, ObjectStorage, ParquetRef


def public_version(row: dict[str, Any]) -> dict[str, Any]:
    return {
        key: row[key]
        for key in (
            "id",
            "dataset_id",
            "version",
            "format",
            "sha256",
            "row_count",
            "schema",
            "created_at",
        )
    }


class DatasetService:
    def __init__(self, engine: Engine, storage: ObjectStorage, limits: UploadSettings) -> None:
        self.engine = engine
        self.storage = storage
        self.limits = limits

    def upload(
        self,
        actor: Actor,
        source: BinaryIO,
        filename: str,
        content_type: str,
        metadata: UploadMetadata,
    ) -> dict[str, Any]:
        if actor.user_id is None or actor.read_only:
            raise ResourceNotFoundError()
        with self.engine.connect() as db:
            Repositories(db, actor=actor).users.get(actor.user_id)
        table, rename = convert(source, filename, content_type, self.limits)
        classification = Classification(metadata.classification)
        with TemporaryFile("w+b") as output:
            pq.write_table(table, output, compression="zstd")
            output.seek(0)
            stored = self.storage.put_parquet(output, classification=classification)
        # Object/DB have no distributed transaction. Failed registration can leave
        # an unreferenced content object; never delete a potentially shared digest.
        with self.engine.begin() as db:
            repositories = Repositories(db, actor=actor)
            dataset = repositories.datasets.create(
                {
                    "name": metadata.name,
                    "source": "synthetic"
                    if classification == Classification.SYNTHETIC
                    else "upload",
                    "classification": classification.value,
                    "license": metadata.license,
                }
            )
            version = repositories.dataset_versions.create(
                {
                    "dataset_id": dataset["id"],
                    "version": 1,
                    "storage_uri": stored.storage_uri,
                    "sha256": stored.reference.sha256,
                    "row_count": table.num_rows,
                    "schema": {f.name: str(f.type) for f in table.schema},
                    "provenance": {
                        "transform": "upload_to_parquet_v1",
                        "classification": classification.value,
                        "column_rename": rename,
                        "input_format": filename.rsplit(".", 1)[-1].lower(),
                        "size_bytes": stored.size_bytes,
                    },
                }
            )
            repositories.audit.create(
                {
                    "entity": "dataset",
                    "entity_id": dataset["id"],
                    "action": "uploaded",
                    "after": {
                        "dataset_version_id": str(version["id"]),
                        "classification": classification.value,
                    },
                }
            )
        return {"dataset": dataset, "version": public_version(version)}

    def list_datasets(self, actor: Actor, limit: int, offset: int) -> list[dict[str, Any]]:
        with self.engine.connect() as db:
            return Repositories(db, actor=actor).datasets.list_page(limit=limit, offset=offset)

    def dataset(self, actor: Actor, identifier: UUID) -> dict[str, Any]:
        with self.engine.connect() as db:
            repositories = Repositories(db, actor=actor)
            dataset = repositories.datasets.get(identifier)
            versions = repositories.dataset_versions.list_page(filters={"dataset_id": identifier})
            return {"dataset": dataset, "versions": [public_version(row) for row in versions]}

    def preview(self, actor: Actor, identifier: UUID, limit: int) -> dict[str, Any]:
        with self.engine.connect() as db:
            repositories = Repositories(db, actor=actor)
            version = repositories.dataset_versions.get(identifier)
            dataset = repositories.datasets.get(version["dataset_id"])
        reference = ParquetRef(version["sha256"], Classification(dataset["classification"]))
        with self.storage.open_parquet(reference) as source:
            parquet = pq.ParquetFile(source, arrow_extensions_enabled=False)
            batch = next(parquet.iter_batches(batch_size=limit, use_threads=False), None)
            rows = batch.to_pylist() if batch is not None else []
        truncated = False
        for row in rows:
            for column, value in row.items():
                if isinstance(value, str) and len(value) > 512:
                    value = value[:512]
                    truncated = True
                row[column] = display_cell(value)
        return {
            "dataset_version_id": identifier,
            "classification": dataset["classification"],
            "schema": version["schema"],
            "rows": rows,
            "row_count": version["row_count"],
            "display_only": True,
            "spreadsheet_strings_escaped": True,
            "truncated_cells": truncated,
        }

    def mapping(self, actor: Actor, identifier: UUID, mapping: ColumnMapping) -> dict[str, Any]:
        with self.engine.begin() as db:
            repositories = Repositories(db, actor=actor)
            version = repositories.dataset_versions.get(identifier)
            if not mapping.columns() <= version["schema"].keys():
                raise DatasetError(422, "unknown_mapping_column")
            # Store declarations, not inferred arms/quality decisions. Never overwrite
            # a mapping already referenced by a run; every PUT creates a new identity.
            row = repositories.column_mappings.create(
                {"dataset_version_id": identifier, "mapping": mapping.model_dump(mode="json")}
            )
            repositories.audit.create(
                {
                    "entity": "column_mapping",
                    "entity_id": row["id"],
                    "action": "created",
                    "after": {"dataset_version_id": str(identifier)},
                }
            )
            return row

    def mappings(
        self, actor: Actor, identifier: UUID, limit: int, offset: int
    ) -> list[dict[str, Any]]:
        with self.engine.connect() as db:
            repositories = Repositories(db, actor=actor)
            repositories.dataset_versions.get(identifier)
            return repositories.column_mappings.list_page(
                filters={"dataset_version_id": identifier}, limit=limit, offset=offset
            )

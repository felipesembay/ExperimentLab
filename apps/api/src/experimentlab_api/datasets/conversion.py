"""Bounded flat CSV/Parquet ingestion: preserve rows, no quality-based cleaning."""

import csv
import io
import math
import re
from typing import Any, BinaryIO

import pyarrow as pa
import pyarrow.parquet as pq

from experimentlab.datasets.silver import snake_case
from experimentlab_api.datasets.models import UploadSettings


class DatasetError(Exception):
    def __init__(self, status: int, code: str) -> None:
        self.status = status
        self.code = code
        super().__init__(code)  # Fixed internal codes only, never submitted data.


def reject_limit(condition: bool) -> None:
    if condition:
        raise DatasetError(413, "dataset_limit_exceeded")


def normalized_names(names: list[str]) -> list[str]:
    if any(len(name.encode("utf-8")) > 512 or any(ord(c) < 32 for c in name) for name in names):
        raise DatasetError(422, "invalid_column_names")
    result = [snake_case(name) for name in names]
    if any(not name or len(name) > 128 for name in result) or len(set(result)) != len(result):
        raise DatasetError(422, "invalid_column_names")
    return result


def scalar_type(dtype: Any) -> bool:
    return bool(
        pa.types.is_null(dtype)
        or pa.types.is_boolean(dtype)
        or pa.types.is_integer(dtype)
        or pa.types.is_floating(dtype)
        or pa.types.is_string(dtype)
        or pa.types.is_large_string(dtype)
        or pa.types.is_timestamp(dtype)
        or pa.types.is_date(dtype)
    )


def inferred_column(values: list[str | None]) -> Any:
    present = [v for v in values if v is not None]
    if present and all(
        re.fullmatch(r"-?(0|[1-9][0-9]*)", v) and len(v) <= 20 and -(2**63) <= int(v) < 2**63
        for v in present
    ):
        return pa.array([int(v) if v is not None else None for v in values], type=pa.int64())
    if (
        present
        and any("." in v or "e" in v.lower() for v in present)
        and all(
            len(v) <= 100
            and re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", v)
            and math.isfinite(float(v))
            and ("." in v or "e" in v.lower() or abs(int(v)) <= 2**53)
            for v in present
        )
    ):
        return pa.array([float(v) if v is not None else None for v in values], type=pa.float64())
    if present and all(v in {"true", "false"} for v in present):
        return pa.array([v == "true" if v is not None else None for v in values], type=pa.bool_())
    return pa.array(values, type=pa.string())


def read_csv(source: BinaryIO, limits: UploadSettings) -> tuple[Any, dict[str, str]]:
    text = io.TextIOWrapper(source, encoding="utf-8-sig", errors="strict", newline="")
    try:
        reader = csv.reader(text, strict=True)
        original = next(reader, [])
        if not original:
            raise DatasetError(422, "empty_dataset")
        reject_limit(len(original) > limits.max_columns)
        names = normalized_names(original)
        columns: list[list[str | None]] = [[] for _ in names]
        decoded = 0
        rows = 0
        for row in reader:
            if len(row) != len(names):
                raise DatasetError(422, "ragged_csv")
            rows += 1
            reject_limit(rows > limits.max_rows or rows * len(names) > limits.max_cells)
            for target, value in zip(columns, row, strict=True):
                size = len(value.encode("utf-8"))
                reject_limit(size > limits.max_cell_bytes)
                decoded += size
                reject_limit(decoded > limits.max_decoded_bytes)
                if "\x00" in value:
                    raise DatasetError(422, "invalid_csv")
                target.append(value if value != "" else None)
        if not rows:
            raise DatasetError(422, "empty_dataset")
        return pa.Table.from_arrays([inferred_column(v) for v in columns], names=names), dict(
            zip(original, names, strict=True)
        )
    except (UnicodeError, csv.Error):
        raise DatasetError(422, "invalid_csv_encoding_or_structure") from None
    finally:
        text.detach()  # The caller owns the upload handle.


def read_parquet(source: BinaryIO, limits: UploadSettings) -> tuple[Any, dict[str, str]]:
    if source.read(4) != b"PAR1":
        raise DatasetError(415, "unsupported_file_type")
    source.seek(0)
    parquet = pq.ParquetFile(
        source,
        thrift_string_size_limit=1024 * 1024,
        thrift_container_size_limit=10000,
        arrow_extensions_enabled=False,
    )
    meta = parquet.metadata
    reject_limit(
        meta.num_rows > limits.max_rows
        or meta.num_columns > limits.max_columns
        or meta.num_rows * meta.num_columns > limits.max_cells
        or meta.num_row_groups > 1024
    )
    if not meta.num_rows or not meta.num_columns:
        raise DatasetError(422, "empty_dataset")
    original = parquet.schema_arrow.names
    names = normalized_names(original)
    if any(not scalar_type(field.type) for field in parquet.schema_arrow):
        raise DatasetError(422, "unsupported_column_type")
    declared_bytes = sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
    reject_limit(declared_bytes > limits.max_decoded_bytes)
    batches = []
    decoded = 0
    for batch in parquet.iter_batches(batch_size=64, use_threads=False):
        decoded += batch.nbytes
        reject_limit(decoded > limits.max_decoded_bytes)
        batch.validate(full=True)
        for col in batch.columns:
            if pa.types.is_string(col.type) or pa.types.is_large_string(col.type):
                for value in col.to_pylist():
                    reject_limit(
                        value is not None and len(value.encode("utf-8")) > limits.max_cell_bytes
                    )
        batches.append(batch)
    table = pa.Table.from_batches(batches).rename_columns(names)
    clean = pa.schema(
        [pa.field(field.name, field.type, nullable=field.nullable) for field in table.schema]
    )
    table = table.cast(clean)
    return table, dict(zip(original, names, strict=True))


def convert(
    source: BinaryIO, filename: str, content_type: str, limits: UploadSettings
) -> tuple[Any, dict[str, str]]:
    if not filename or len(filename) > 255 or any(c in filename for c in ("/", "\\", "\x00")):
        raise DatasetError(415, "unsupported_file_type")
    source.seek(0, 2)
    reject_limit(source.tell() > limits.max_bytes)
    source.seek(0)
    suffix = filename.rsplit(".", 1)[-1].lower()
    try:
        if suffix == "csv" and content_type in {
            "text/csv",
            "application/csv",
            "application/octet-stream",
        }:
            table, rename = read_csv(source, limits)
        elif suffix == "parquet" and content_type in {
            "application/octet-stream",
            "application/vnd.apache.parquet",
        }:
            table, rename = read_parquet(source, limits)
        else:
            raise DatasetError(415, "unsupported_file_type")
        reject_limit(table.nbytes > limits.max_decoded_bytes)
        return table, rename
    except (pa.ArrowException, OSError, ValueError, OverflowError):
        raise DatasetError(422, "invalid_dataset") from None


def display_cell(value: Any) -> Any:
    """Display-only spreadsheet text escaping; never applied to stored analysis values."""
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(tuple("=+-@＝＋－＠"))
    ):
        return "'" + value
    if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 2**53 - 1:
        return str(value)  # Preserve precision in JavaScript display clients.
    if isinstance(value, float) and not math.isfinite(value):
        return None  # JSON has no NaN/Infinity representation.
    return value

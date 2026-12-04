"""Bounded streaming snapshots and Parquet metadata validation (never row cleaning)."""

import hashlib
from typing import BinaryIO

import pyarrow as pa
import pyarrow.parquet as pq

from experimentlab_api.storage.contracts import (
    CHUNK_BYTES,
    Classification,
    IntegrityError,
    InvalidParquetError,
    ObjectTooLargeError,
    ParquetRef,
)


def check_limit(limit: int) -> None:
    if not 1 <= limit <= 1024 * 1024 * 1024:
        raise ValueError("Object limit must be between 1 byte and 1 GiB")


def snapshot(source: BinaryIO, target: BinaryIO, max_bytes: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(CHUNK_BYTES):
        if not isinstance(chunk, bytes):
            raise TypeError("A binary input stream is required")
        size += len(chunk)
        if size > max_bytes:
            raise ObjectTooLargeError("Object exceeds the configured byte limit")
        digest.update(chunk)
        target.write(chunk)
    target.flush()
    target.seek(0)
    return digest.hexdigest(), size


def parquet_rows(stream: BinaryIO) -> int:
    try:
        stream.seek(0)
        parquet = pq.ParquetFile(
            stream, thrift_string_size_limit=1024 * 1024, thrift_container_size_limit=100000
        )
        rows = int(parquet.metadata.num_rows)
        stream.seek(0)
        return rows
    except (pa.ArrowException, OSError, ValueError):
        raise InvalidParquetError("Object is not a supported Parquet file") from None


def describe(
    stream: BinaryIO, digest: str, classification: Classification
) -> tuple[ParquetRef, int]:
    reference = ParquetRef(digest, classification)
    return reference, parquet_rows(stream)


def verify(stream: BinaryIO, reference: ParquetRef, actual_sha256: str) -> None:
    if actual_sha256 != reference.sha256:
        raise IntegrityError("Stored object does not match its SHA-256 address")
    parquet_rows(stream)

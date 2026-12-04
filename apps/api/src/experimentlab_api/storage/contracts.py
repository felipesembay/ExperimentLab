"""Backend-neutral references; no user-supplied paths, URLs or filenames."""

import re
from contextlib import AbstractContextManager
from dataclasses import dataclass
from enum import StrEnum
from typing import BinaryIO, Protocol

DEFAULT_MAX_BYTES = 128 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024


class StorageError(Exception):
    """A storage operation failed; messages exclude data, credentials and paths."""


class ObjectNotFoundError(StorageError):
    """Requested object is absent."""


class IntegrityError(StorageError):
    """Stored bytes do not match the content address."""


class InvalidParquetError(StorageError):
    """Input has no valid unencrypted Parquet metadata."""


class ObjectTooLargeError(StorageError):
    """The configured object limit was exceeded."""


class Classification(StrEnum):
    EXPERIMENTAL = "experimental"
    OBSERVATIONAL = "observational"
    SYNTHETIC = "synthetic"


@dataclass(frozen=True)
class ParquetRef:
    sha256: str
    classification: Classification

    def __post_init__(self) -> None:
        if re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise ValueError("Expected a lowercase SHA-256 digest")
        if not isinstance(self.classification, Classification):
            raise ValueError("Expected an explicit Classification")

    @property
    def key(self) -> str:
        return f"datasets/{self.classification}/sha256/{self.sha256[:2]}/{self.sha256}.parquet"


@dataclass(frozen=True)
class StoredObject:
    reference: ParquetRef
    storage_uri: str
    size_bytes: int
    row_count: int


class ObjectStorage(Protocol):
    def put_parquet(self, source: BinaryIO, *, classification: Classification) -> StoredObject: ...
    def open_parquet(self, reference: ParquetRef) -> AbstractContextManager[BinaryIO]: ...

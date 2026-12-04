"""Atomic no-overwrite publication on one local filesystem."""

import contextlib
import os
import stat
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO, cast

from experimentlab_api.storage.contracts import (
    DEFAULT_MAX_BYTES,
    Classification,
    ObjectNotFoundError,
    ParquetRef,
    StorageError,
    StoredObject,
)
from experimentlab_api.storage.validation import check_limit, describe, snapshot, verify


class LocalObjectStorage:
    def __init__(self, root: str | Path, *, max_bytes: int = DEFAULT_MAX_BYTES) -> None:
        check_limit(max_bytes)
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.max_bytes = max_bytes

    def _safe_path(self, key: str) -> Path:
        path = self.root
        for component in key.split("/"):
            path /= component
            if path.is_symlink():
                raise StorageError("Symlinks are not allowed in the object namespace")
        if not path.resolve().is_relative_to(self.root):
            raise StorageError("Object path is outside its configured namespace")
        return path

    def put_parquet(self, source: BinaryIO, *, classification: Classification) -> StoredObject:
        staging = self._safe_path(".staging")
        staging.mkdir(exist_ok=True, mode=0o700)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(mode="w+b", dir=staging, delete=False) as output:
                temporary = Path(output.name)
                stream = cast(BinaryIO, output.file)
                digest, size = snapshot(source, stream, self.max_bytes)
                reference, rows = describe(stream, digest, classification)
                os.fsync(output.fileno())
            destination = self._safe_path(reference.key)
            destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            destination = self._safe_path(reference.key)
            try:
                os.link(temporary, destination)
            except FileExistsError:
                # Never overwrite even a corrupt object: surface it for investigation.
                with self.open_parquet(reference):
                    pass
            directory = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
            return StoredObject(reference, f"local://{reference.key}", size, rows)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @contextlib.contextmanager
    def open_parquet(self, reference: ParquetRef) -> Iterator[BinaryIO]:
        path = self._safe_path(reference.key)
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            raise ObjectNotFoundError("Object was not found") from None
        except OSError:
            raise StorageError("Cannot open the local object") from None
        with os.fdopen(descriptor, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise StorageError("Object is not a regular file")
            # Snapshot prevents mutation between verification and consumption.
            with tempfile.TemporaryFile(mode="w+b") as verified:
                digest, _ = snapshot(source, verified, self.max_bytes)
                verify(verified, reference, digest)
                yield verified

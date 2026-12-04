"""S3-compatible conditional publication; no bucket creation or public ACLs."""

import base64
import contextlib
import hashlib
import tempfile
from collections.abc import Iterator
from typing import Any, BinaryIO, Protocol

from botocore.exceptions import BotoCoreError, ClientError

from experimentlab_api.storage.contracts import (
    CHUNK_BYTES,
    DEFAULT_MAX_BYTES,
    Classification,
    ObjectNotFoundError,
    ObjectTooLargeError,
    ParquetRef,
    StorageError,
    StoredObject,
)
from experimentlab_api.storage.validation import check_limit, describe, snapshot, verify


class S3Client(Protocol):
    def put_object(self, **kwargs: Any) -> dict[str, Any]: ...
    def get_object(self, **kwargs: Any) -> dict[str, Any]: ...


class S3ObjectStorage:
    def __init__(
        self, client: S3Client, bucket: str, *, max_bytes: int = DEFAULT_MAX_BYTES
    ) -> None:
        check_limit(max_bytes)
        if not bucket or "/" in bucket or ":" in bucket:
            raise ValueError("Expected a configured bucket name, not a URL")
        self.client = client
        self.bucket = bucket
        self.max_bytes = max_bytes

    def put_parquet(self, source: BinaryIO, *, classification: Classification) -> StoredObject:
        with tempfile.TemporaryFile(mode="w+b") as staged:
            digest, size = snapshot(source, staged, self.max_bytes)
            reference, rows = describe(staged, digest, classification)
            # MD5 is only the standard transport checksum; SHA-256 is the object identity.
            transport = hashlib.md5(usedforsecurity=False)
            while chunk := staged.read(CHUNK_BYTES):
                transport.update(chunk)
            for _ in range(3):
                staged.seek(0)
                try:
                    self.client.put_object(
                        Bucket=self.bucket,
                        Key=reference.key,
                        Body=staged,
                        ContentLength=size,
                        ContentType="application/vnd.apache.parquet",
                        ContentMD5=base64.b64encode(transport.digest()).decode("ascii"),
                        IfNoneMatch="*",
                        Metadata={"sha256": digest, "classification": str(classification)},
                    )
                    return StoredObject(
                        reference, f"s3://{self.bucket}/{reference.key}", size, rows
                    )
                except ClientError as error:
                    code = error.response.get("Error", {}).get("Code")
                    if code in {"PreconditionFailed", "412"}:
                        try:
                            with self.open_parquet(reference):
                                pass  # Idempotent only after verifying actual existing bytes.
                        except ObjectNotFoundError:
                            continue  # Deleted between conditional PUT and verification.
                        return StoredObject(
                            reference, f"s3://{self.bucket}/{reference.key}", size, rows
                        )
                    if code in {"ConditionalRequestConflict", "409"}:
                        continue
                    raise StorageError("S3 write failed") from None
                except BotoCoreError:
                    raise StorageError("S3 write failed") from None
        raise StorageError("S3 conditional write could not be completed after bounded retries")

    @contextlib.contextmanager
    def open_parquet(self, reference: ParquetRef) -> Iterator[BinaryIO]:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=reference.key)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "NotFound", "404"}:
                raise ObjectNotFoundError("Object was not found") from None
            raise StorageError("S3 read failed") from None
        except BotoCoreError:
            raise StorageError("S3 read failed") from None
        body = response["Body"]
        try:
            if response.get("ContentLength", 0) > self.max_bytes:
                raise ObjectTooLargeError("Stored object exceeds the configured byte limit")
            with tempfile.TemporaryFile(mode="w+b") as verified:
                try:
                    digest, _ = snapshot(body, verified, self.max_bytes)
                except (BotoCoreError, OSError):
                    raise StorageError("S3 response stream failed") from None
                verify(verified, reference, digest)
                yield verified
        finally:
            body.close()

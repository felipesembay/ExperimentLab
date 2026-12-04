"""Synthetic Parquet, local atomic writes and official SDK stubs; no cloud calls."""

import base64
import builtins
import hashlib
import io
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber
from pydantic import ValidationError

from experimentlab_api.storage import (
    Classification,
    IntegrityError,
    InvalidParquetError,
    LocalObjectStorage,
    ObjectNotFoundError,
    ObjectTooLargeError,
    ParquetRef,
    StorageError,
)
from experimentlab_api.storage.s3 import S3ObjectStorage
from experimentlab_api.storage.settings import StorageSettings, build_storage


@pytest.fixture
def synthetic_parquet() -> bytes:
    table = pa.table({"synthetic_unit": [1, 2, 3], "synthetic_outcome": [0, 1, 1]})
    table = table.replace_schema_metadata({"classification": "synthetic"})
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression="zstd")
    return buffer.getvalue()


def reference(data: bytes) -> ParquetRef:
    return ParquetRef(hashlib.sha256(data).hexdigest(), Classification.SYNTHETIC)


def s3_client() -> Any:
    # Explicit synthetic credentials prevent any provider-chain/metadata lookup.
    return boto3.client(
        "s3",
        endpoint_url="https://synthetic.invalid",
        region_name="us-east-1",
        aws_access_key_id="synthetic",
        aws_secret_access_key="synthetic-secret",
    )


def get_response(data: bytes, *, length: int | None = None) -> dict[str, Any]:
    return {
        "Body": StreamingBody(io.BytesIO(data), len(data)),
        "ContentLength": len(data) if length is None else length,
    }


def put_request(data: bytes) -> dict[str, Any]:
    return {
        "Bucket": "synthetic-bucket",
        "Key": reference(data).key,
        "Body": ANY,
        "ContentLength": len(data),
        "ContentType": "application/vnd.apache.parquet",
        "ContentMD5": base64.b64encode(hashlib.md5(data, usedforsecurity=False).digest()).decode(
            "ascii"
        ),
        "IfNoneMatch": "*",
        "Metadata": {"sha256": reference(data).sha256, "classification": "synthetic"},
    }


def test_local_roundtrip_and_existing_object_are_byte_identical(
    tmp_path: Path, synthetic_parquet: bytes
) -> None:
    store = LocalObjectStorage(tmp_path)
    source = io.BytesIO(synthetic_parquet)
    blob = store.put_parquet(source, classification=Classification.SYNTHETIC)
    assert not source.closed
    assert blob.reference == reference(synthetic_parquet)
    assert blob.size_bytes == len(synthetic_parquet)
    assert blob.row_count == 3
    assert blob.storage_uri == f"local://{blob.reference.key}"
    assert "/synthetic/" in blob.storage_uri
    with store.open_parquet(blob.reference) as verified:
        assert verified.read() == synthetic_parquet
    assert verified.closed
    repeated = store.put_parquet(
        io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
    )
    assert repeated == blob
    assert list((tmp_path / ".staging").iterdir()) == []
    assert len(list(tmp_path.rglob("*.parquet"))) == 1


def test_concurrent_local_publication_never_exposes_partial_bytes(
    tmp_path: Path, synthetic_parquet: bytes
) -> None:
    store = LocalObjectStorage(tmp_path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(
                store.put_parquet,
                io.BytesIO(synthetic_parquet),
                classification=Classification.SYNTHETIC,
            )
            for _ in range(8)
        ]
        blobs = [future.result(timeout=5) for future in futures]
    assert len({blob.storage_uri for blob in blobs}) == 1
    with store.open_parquet(blobs[0].reference) as verified:
        assert verified.read() == synthetic_parquet
    assert list((tmp_path / ".staging").iterdir()) == []


@pytest.mark.parametrize("data", [b"", b"synthetic,csv\n1,2", b"PAR1corruptPAR1"])
def test_invalid_parquet_is_not_published_and_temporary_files_are_removed(
    tmp_path: Path, data: bytes
) -> None:
    with pytest.raises(InvalidParquetError):
        LocalObjectStorage(tmp_path).put_parquet(
            io.BytesIO(data), classification=Classification.SYNTHETIC
        )
    assert list(tmp_path.rglob("*.parquet")) == []
    assert list((tmp_path / ".staging").iterdir()) == []


def test_byte_limit_corruption_and_missing_object(tmp_path: Path, synthetic_parquet: bytes) -> None:
    store = LocalObjectStorage(tmp_path, max_bytes=10)
    with pytest.raises(ObjectTooLargeError):
        store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    store = LocalObjectStorage(tmp_path)
    ref = reference(synthetic_parquet)
    with pytest.raises(ObjectNotFoundError), store.open_parquet(ref):
        pytest.fail("Missing bytes must not be exposed")
    blob = store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    path = tmp_path / blob.reference.key
    path.write_bytes(b"synthetic corruption")
    with pytest.raises(IntegrityError):
        store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    assert path.read_bytes() == b"synthetic corruption"
    with pytest.raises(IntegrityError), store.open_parquet(blob.reference):
        pytest.fail("Unverified bytes must not be exposed")


def test_reader_gets_an_immutable_snapshot(tmp_path: Path, synthetic_parquet: bytes) -> None:
    store = LocalObjectStorage(tmp_path)
    blob = store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    with store.open_parquet(blob.reference) as verified:
        (tmp_path / blob.reference.key).write_bytes(b"synthetic later mutation")
        assert verified.read() == synthetic_parquet


def test_symlinks_and_nonregular_files_are_refused(
    tmp_path: Path, synthetic_parquet: bytes
) -> None:
    root = tmp_path / "objects"
    outside = tmp_path / "synthetic-outside"
    outside.mkdir()
    store = LocalObjectStorage(root)
    (root / "datasets").symlink_to(outside, target_is_directory=True)
    with pytest.raises(StorageError, match="Symlinks"):
        store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    assert list(outside.iterdir()) == []
    (root / "datasets").unlink()
    ref = reference(synthetic_parquet)
    path = root / ref.key
    path.parent.mkdir(parents=True)
    os.mkfifo(path)
    with pytest.raises(StorageError, match="regular file"), store.open_parquet(ref):
        pytest.fail("FIFO must not be exposed or block")


@pytest.mark.parametrize(
    "digest", ["../escape", "A" * 64, "a" * 63, "a" * 65, "a" * 64 + "/secret"]
)
def test_content_reference_rejects_paths_and_noncanonical_hashes(digest: str) -> None:
    with pytest.raises(ValueError, match="SHA-256"):
        ParquetRef(digest, Classification.SYNTHETIC)


def test_s3_request_is_conditional_and_metadata_is_classified(synthetic_parquet: bytes) -> None:
    client = s3_client()
    with Stubber(client) as stub:
        stub.add_response("put_object", {}, put_request(synthetic_parquet))
        store = S3ObjectStorage(client, "synthetic-bucket")
        blob = store.put_parquet(
            io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
        )
        assert blob.storage_uri == f"s3://synthetic-bucket/{reference(synthetic_parquet).key}"
        assert blob.row_count == 3
        body = get_response(synthetic_parquet)
        stub.add_response(
            "get_object", body, {"Bucket": "synthetic-bucket", "Key": blob.reference.key}
        )
        with store.open_parquet(blob.reference) as verified:
            assert verified.read() == synthetic_parquet
        assert body["Body"]._raw_stream.closed
        stub.assert_no_pending_responses()


def test_s3_duplicate_is_verified_not_overwritten(synthetic_parquet: bytes) -> None:
    client = s3_client()
    ref = reference(synthetic_parquet)
    with Stubber(client) as stub:
        stub.add_client_error(
            "put_object",
            "PreconditionFailed",
            http_status_code=412,
            expected_params=put_request(synthetic_parquet),
        )
        stub.add_response(
            "get_object",
            get_response(synthetic_parquet),
            {"Bucket": "synthetic-bucket", "Key": ref.key},
        )
        assert (
            S3ObjectStorage(client, "synthetic-bucket")
            .put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
            .reference
            == ref
        )
        stub.assert_no_pending_responses()


def test_s3_retries_conditional_conflict_and_delete_race(synthetic_parquet: bytes) -> None:
    client = s3_client()
    with Stubber(client) as stub:
        stub.add_client_error(
            "put_object",
            "ConditionalRequestConflict",
            http_status_code=409,
            expected_params=put_request(synthetic_parquet),
        )
        stub.add_client_error(
            "put_object",
            "PreconditionFailed",
            http_status_code=412,
            expected_params=put_request(synthetic_parquet),
        )
        stub.add_client_error(
            "get_object",
            "NoSuchKey",
            http_status_code=404,
            expected_params={"Bucket": "synthetic-bucket", "Key": reference(synthetic_parquet).key},
        )
        stub.add_response("put_object", {}, put_request(synthetic_parquet))
        S3ObjectStorage(client, "synthetic-bucket").put_parquet(
            io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
        )
        stub.assert_no_pending_responses()


def test_s3_conflicts_are_bounded(synthetic_parquet: bytes) -> None:
    client = s3_client()
    with Stubber(client) as stub:
        for _ in range(3):
            stub.add_client_error("put_object", "ConditionalRequestConflict", http_status_code=409)
        with pytest.raises(StorageError, match="bounded retries"):
            S3ObjectStorage(client, "synthetic-bucket").put_parquet(
                io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
            )
        stub.assert_no_pending_responses()


@pytest.mark.parametrize(
    ("data", "length", "error"),
    [
        (b"synthetic corruption", None, IntegrityError),
        (b"x", 999999999, ObjectTooLargeError),
    ],
)
def test_s3_rejects_corruption_or_oversized_download_and_closes_body(
    synthetic_parquet: bytes, data: bytes, length: int | None, error: type[StorageError]
) -> None:
    client = s3_client()
    response = get_response(data, length=length)
    with Stubber(client) as stub:
        stub.add_response("get_object", response)
        with (
            pytest.raises(error),
            S3ObjectStorage(client, "synthetic-bucket").open_parquet(reference(synthetic_parquet)),
        ):
            pytest.fail("Unverified bytes must not be exposed")
        assert response["Body"]._raw_stream.closed


@pytest.mark.parametrize("code", ["AccessDenied", "NoSuchBucket"])
def test_s3_read_errors_are_not_reported_as_missing_or_fallback(
    synthetic_parquet: bytes, code: str
) -> None:
    client = s3_client()
    with Stubber(client) as stub:
        stub.add_client_error(
            "get_object",
            code,
            service_message="synthetic-secret",
            http_status_code=404 if code == "NoSuchBucket" else 403,
        )
        with (
            pytest.raises(StorageError, match="S3 read failed") as error,
            S3ObjectStorage(client, "synthetic-bucket").open_parquet(reference(synthetic_parquet)),
        ):
            pytest.fail("Failed reads cannot succeed")
        assert not isinstance(error.value, ObjectNotFoundError)
        assert "synthetic-secret" not in str(error.value)


def test_s3_write_error_and_existing_corruption_are_not_hidden(synthetic_parquet: bytes) -> None:
    client = s3_client()
    store = S3ObjectStorage(client, "synthetic-bucket")
    with Stubber(client) as stub:
        stub.add_client_error("put_object", "AccessDenied", service_message="synthetic-secret")
        with pytest.raises(StorageError, match="S3 write failed"):
            store.put_parquet(
                io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
            )
        stub.add_client_error("put_object", "PreconditionFailed", http_status_code=412)
        stub.add_response("get_object", get_response(b"synthetic corruption"))
        with pytest.raises(IntegrityError):
            store.put_parquet(
                io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC
            )
        stub.assert_no_pending_responses()


def test_storage_factory_defaults_to_local_and_keeps_credentials_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("S3_BUCKET", "S3_ENDPOINT_URL", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("EXPERIMENTLAB_OBJECT_DIR", str(tmp_path))
    assert isinstance(build_storage(), LocalObjectStorage)
    settings = StorageSettings(
        S3_BUCKET="synthetic-bucket",
        S3_ENDPOINT_URL="http://localhost:19000",
        S3_ACCESS_KEY_ID="synthetic-secret",
        S3_SECRET_ACCESS_KEY="synthetic-secret",
    )
    assert "synthetic-secret" not in repr(settings)
    assert isinstance(build_storage(settings), S3ObjectStorage)


@pytest.mark.parametrize(
    "values",
    [
        {"S3_ENDPOINT_URL": "https://synthetic.invalid"},
        {"S3_BUCKET": "synthetic-bucket", "S3_ACCESS_KEY_ID": "synthetic-secret"},
        {"S3_BUCKET": "../../synthetic"},
        {"S3_BUCKET": "synthetic-bucket", "S3_ENDPOINT_URL": "https://synthetic-secret@host"},
        {"S3_BUCKET": "synthetic-bucket", "S3_ENDPOINT_URL": "file:///synthetic-secret"},
        {"EXPERIMENTLAB_STORAGE_MAX_BYTES": 0},
    ],
)
def test_invalid_storage_settings_fail_explicitly_without_exposing_secrets(
    values: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError) as error:
        StorageSettings(**values)
    assert "synthetic-secret" not in str(error.value)


def test_interrupted_input_leaves_no_partial_local_object(tmp_path: Path) -> None:
    class InterruptedSource:
        def read(self, size: int) -> bytes:
            raise OSError("synthetic interrupted input")

    with pytest.raises(OSError, match="synthetic interrupted"):
        LocalObjectStorage(tmp_path).put_parquet(
            InterruptedSource(), classification=Classification.SYNTHETIC
        )
    assert list(tmp_path.rglob("*.parquet")) == []
    assert list((tmp_path / ".staging").iterdir()) == []


def test_truncated_s3_stream_is_not_a_successful_read(synthetic_parquet: bytes) -> None:
    client = s3_client()
    response = {
        "Body": StreamingBody(io.BytesIO(synthetic_parquet[:10]), len(synthetic_parquet)),
        "ContentLength": len(synthetic_parquet),
    }
    with Stubber(client) as stub:
        stub.add_response("get_object", response)
        with (
            pytest.raises(StorageError, match="stream failed"),
            S3ObjectStorage(client, "synthetic-bucket").open_parquet(reference(synthetic_parquet)),
        ):
            pytest.fail("Truncated bytes cannot be exposed")
        assert response["Body"]._raw_stream.closed


def test_download_limit_does_not_trust_content_length(synthetic_parquet: bytes) -> None:
    client = s3_client()
    response = get_response(synthetic_parquet, length=1)
    with Stubber(client) as stub:
        stub.add_response("get_object", response)
        with (
            pytest.raises(ObjectTooLargeError),
            S3ObjectStorage(client, "synthetic-bucket", max_bytes=10).open_parquet(
                reference(synthetic_parquet)
            ),
        ):
            pytest.fail("The actual stream size must be bounded")
        assert response["Body"]._raw_stream.closed


def test_connection_errors_remain_explicit_and_sanitized(synthetic_parquet: bytes) -> None:
    class DisconnectedClient:
        def get_object(self, **kwargs: Any) -> dict[str, Any]:
            raise EndpointConnectionError(endpoint_url="https://synthetic-secret.invalid")

        def put_object(self, **kwargs: Any) -> dict[str, Any]:
            raise EndpointConnectionError(endpoint_url="https://synthetic-secret.invalid")

    store = S3ObjectStorage(DisconnectedClient(), "synthetic-bucket")
    with pytest.raises(StorageError, match="S3 write failed"):
        store.put_parquet(io.BytesIO(synthetic_parquet), classification=Classification.SYNTHETIC)
    with (
        pytest.raises(StorageError, match="S3 read failed") as error,
        store.open_parquet(reference(synthetic_parquet)),
    ):
        pytest.fail("Network errors cannot silently use local data")
    assert "synthetic-secret" not in str(error.value)


def test_local_backend_does_not_require_optional_s3_sdk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    actual_import = builtins.__import__

    def without_sdk(name: str, *args: Any, **kwargs: Any) -> Any:
        if name.split(".")[0] in {"boto3", "botocore"}:
            raise ModuleNotFoundError("synthetic absent optional SDK")
        return actual_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_sdk)
    local = StorageSettings(EXPERIMENTLAB_OBJECT_DIR=tmp_path)
    assert isinstance(build_storage(local), LocalObjectStorage)
    with pytest.raises(StorageError, match=r"Install experimentlab-api\[s3\]"):
        build_storage(StorageSettings(S3_BUCKET="synthetic-bucket"))

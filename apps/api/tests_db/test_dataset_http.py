"""Synthetic dataset HTTP lifecycle with real sessions, storage and runtime grants."""

import io
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID, uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import sqlalchemy as sa
from alembic import command
from conftest import migration_config, temporary_database
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from experimentlab_api.auth.service import AuthService
from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.datasets.models import UploadSettings
from experimentlab_api.db import schema as s
from experimentlab_api.main import create_app
from experimentlab_api.repositories.scoped import AuditRepository
from experimentlab_api.settings import Settings
from experimentlab_api.storage import Classification, LocalObjectStorage, ParquetRef, StorageError

ORIGIN = "https://synthetic.example.com"
CSV = b'User ID,Arm,Outcome,Note\n001,A,1,"=HYPERLINK(synthetic)"\n002,B,0,synthetic\n'
MAPPING = {
    "user_id": "user_id",
    "treatment": "arm",
    "outcomes": ["outcome"],
    "treatment_labels": {"A": "control", "B": "treatment"},
}


@pytest.fixture(scope="module")
def dataset_database() -> Iterator[Engine]:
    with temporary_database() as engine:
        with engine.begin() as db:
            command.upgrade(migration_config(db), "head")
        yield engine


def sign_in(c: TestClient) -> dict[str, str]:
    email = f"synthetic-{uuid4().hex}@example.com"
    csrf = c.get("/api/v1/auth/csrf").json()["csrf_token"]
    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
    body = {"email": email, "password": "synthetic-password-123"}
    assert c.post("/api/v1/auth/register", json=body, headers=headers).status_code == 202
    login = c.post("/api/v1/auth/login", json=body, headers=headers)
    assert login.status_code == 200
    headers["X-CSRF-Token"] = login.json()["csrf_token"]
    return headers


@pytest.fixture
def environment(dataset_database: Engine, tmp_path: Path) -> Iterator[tuple]:
    runtime = sa.create_engine(
        dataset_database.url, connect_args={"options": "-c role=experimentlab_app"}
    )
    auth = AuthService(
        runtime,
        AuthSettings(
            secret="synthetic-session-secret-32-characters",
            login_ip_limit=100,
            login_identity_limit=100,
            request_ip_limit=10000,
            request_user_limit=10000,
        ),
    )
    with runtime.begin() as db:
        db.execute(s.auth_rate_limits.delete())
    storage = LocalObjectStorage(tmp_path / "objects")
    app = create_app(
        Settings(cors_allowed_origins=(ORIGIN,)),
        auth=auth,
        storage=storage,
        upload_limits=UploadSettings(max_mb=1),
    )
    with TestClient(app, base_url=ORIGIN) as c:
        yield c, sign_in(c), storage, runtime, app
    runtime.dispose()


def upload(c: TestClient, headers: dict[str, str], data: bytes = CSV, **fields: str) -> object:
    return c.post(
        "/api/v1/datasets/uploads",
        headers=headers,
        files={"file": ("synthetic.csv", data, "text/csv")},
        data={"name": "synthetic fixture", "classification": "synthetic", **fields},
    )


def test_upload_preview_metadata_checksum_and_audit(
    environment: tuple, capsys: pytest.CaptureFixture[str]
) -> None:
    c, headers, storage, engine, _ = environment
    response = upload(c, headers)
    assert response.status_code == 201, response.text
    result = response.json()
    version = result["version"]
    assert result["dataset"]["source"] == "synthetic"
    assert result["dataset"]["classification"] == "synthetic"
    assert "storage_uri" not in response.text
    assert version["row_count"] == 2
    assert version["schema"]["user_id"] == "string"
    reference = ParquetRef(version["sha256"], Classification.SYNTHETIC)
    with storage.open_parquet(reference) as source:
        original = pq.read_table(source)
        assert original["note"].to_pylist()[0] == "=HYPERLINK(synthetic)"
    preview = c.get(f"/api/v1/dataset-versions/{version['id']}/preview?limit=1")
    assert preview.status_code == 200
    assert preview.json()["rows"][0]["note"] == "'=HYPERLINK(synthetic)"
    assert preview.json()["rows"][0]["user_id"] == "001"
    assert preview.json()["display_only"] is True
    assert (
        c.get(f"/api/v1/datasets/{result['dataset']['id']}").json()["versions"][0]["id"]
        == version["id"]
    )
    assert result["dataset"]["id"] in c.get("/api/v1/datasets").text
    with engine.connect() as db:
        stored = (
            db.execute(
                sa.select(s.dataset_versions).where(s.dataset_versions.c.id == UUID(version["id"]))
            )
            .mappings()
            .one()
        )
        assert stored["provenance"]["column_rename"]["User ID"] == "user_id"
        assert (
            db.execute(
                sa.select(s.audit_log.c.action).where(
                    s.audit_log.c.entity_id == UUID(result["dataset"]["id"])
                )
            ).scalar_one()
            == "uploaded"
        )
    assert "HYPERLINK" not in capsys.readouterr().out


def test_mapping_is_immutable_and_audited(environment: tuple) -> None:
    c, headers, _, engine, _ = environment
    version = upload(c, headers).json()["version"]["id"]
    path = f"/api/v1/dataset-versions/{version}/mapping"
    first = c.put(path, json=MAPPING, headers=headers)
    second = c.put(path, json={**MAPPING, "revenue": "outcome"}, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    persisted = c.get(path).json()["mappings"]
    assert len(persisted) == 2
    assert next(m for m in persisted if m["id"] == first.json()["id"])["mapping"]["revenue"] is None
    with engine.connect() as db:
        assert (
            db.execute(
                sa.select(s.audit_log.c.action).where(
                    s.audit_log.c.entity_id == UUID(first.json()["id"])
                )
            ).scalar_one()
            == "created"
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"outcomes": []},
        {"outcomes": ["unknown"]},
        {"user_id": "arm"},
        {"treatment_labels": {"A": "control"}},
        {"treatment_labels": {"A": "same", "B": "same"}},
        {"covariates": ["unknown"]},
        {"covariates": ["outcome"]},
        {"outcomes": ["outcome", "outcome"]},
        {"owner_id": "forged"},
    ],
)
def test_invalid_mapping(environment: tuple, changes: dict) -> None:
    c, headers, _, _, _ = environment
    identifier = upload(c, headers).json()["version"]["id"]
    response = c.put(
        f"/api/v1/dataset-versions/{identifier}/mapping",
        json={**MAPPING, **changes},
        headers=headers,
    )
    assert response.status_code == 422
    assert "unknown" not in response.text or response.json()["detail"] == "unknown_mapping_column"


def test_cross_user_and_missing_are_404(
    environment: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner, headers, storage, _, app = environment
    result = upload(owner, headers).json()
    with TestClient(app, base_url=ORIGIN) as stranger:
        other_headers = sign_in(stranger)
        for identifier in [result["dataset"]["id"], str(uuid4())]:
            assert stranger.get(f"/api/v1/datasets/{identifier}").status_code == 404

        def no_storage(*args: object, **kwargs: object) -> None:
            pytest.fail("Unauthorized request touched object storage")

        monkeypatch.setattr(storage, "open_parquet", no_storage)
        for identifier in [result["version"]["id"], str(uuid4())]:
            for suffix in ("preview", "mapping"):
                assert (
                    stranger.get(f"/api/v1/dataset-versions/{identifier}/{suffix}").status_code
                    == 404
                )
            assert (
                stranger.put(
                    f"/api/v1/dataset-versions/{identifier}/mapping",
                    json=MAPPING,
                    headers=other_headers,
                ).status_code
                == 404
            )
        assert result["dataset"]["id"] not in stranger.get("/api/v1/datasets").text


def test_anonymous_and_csrf_fail_before_upload(environment: tuple) -> None:
    c, headers, _, engine, app = environment
    with TestClient(app, base_url=ORIGIN) as anonymous:
        assert upload(anonymous, {"Origin": ORIGIN}).status_code == 401
    assert upload(c, {"Origin": ORIGIN}).status_code == 403
    assert upload(c, {**headers, "Origin": "https://attacker.example.com"}).status_code == 403
    with engine.connect() as db:
        user = UUID(c.get("/api/v1/me").json()["user"]["id"])
        assert (
            db.execute(
                sa.select(sa.func.count())
                .select_from(s.datasets)
                .where(s.datasets.c.owner_id == user)
            ).scalar_one()
            == 0
        )


@pytest.mark.parametrize("variant", ["missing", "duplicate", "extra", "two-files", "wrong-mime"])
def test_multipart_validation(environment: tuple, variant: str) -> None:
    c, headers, _, _, _ = environment
    parts = [
        ("file", ("synthetic.csv", CSV, "text/csv")),
        ("name", (None, "synthetic")),
        ("classification", (None, "synthetic")),
    ]
    if variant == "missing":
        parts = parts[1:]
    elif variant == "duplicate":
        parts.append(("name", (None, "duplicate")))
    elif variant == "extra":
        parts.append(("owner_id", (None, "forged")))
    elif variant == "two-files":
        parts.append(("file2", ("synthetic.csv", CSV, "text/csv")))
    else:
        response = c.post(
            "/api/v1/datasets/uploads", content=CSV, headers={**headers, "Content-Type": "text/csv"}
        )
        assert response.status_code == 415
        return
    assert c.post("/api/v1/datasets/uploads", headers=headers, files=parts).status_code in {
        400,
        422,
    }


def test_actual_streamed_size_caps_and_mapping_body(environment: tuple) -> None:
    c, headers, _, _, _ = environment
    # No Content-Length; body is rejected before multipart parser sees any bytes.
    response = c.post(
        "/api/v1/datasets/uploads",
        headers={**headers, "Content-Type": "multipart/form-data; boundary=synthetic"},
        content=iter([b"x" * (1024 * 1024 + 65537)]),
    )
    assert response.status_code == 413
    # Multipart fits envelope, but the file itself exceeds the independent cap.
    assert upload(c, headers, b"a\n" + b"x" * (1024 * 1024)).status_code == 413
    response = c.put(
        f"/api/v1/dataset-versions/{uuid4()}/mapping",
        content=iter([b" " * 65537]),
        headers={**headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 413


def test_parquet_upload_roundtrip_and_preview_nonfinite(environment: tuple) -> None:
    c, headers, _, _, _ = environment
    output = io.BytesIO()
    pq.write_table(
        pa.table({"id": [1, 2], "arm": ["A", "B"], "outcome": [float("nan"), -1.0]}), output
    )
    response = c.post(
        "/api/v1/datasets/uploads",
        files={"file": ("synthetic.parquet", output.getvalue(), "application/octet-stream")},
        data={"name": "synthetic parquet", "classification": "synthetic"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    version = response.json()["version"]["id"]
    rows = c.get(f"/api/v1/dataset-versions/{version}/preview").json()["rows"]
    assert rows[0]["outcome"] is None
    assert rows[1]["outcome"] == -1.0
    assert c.get(f"/api/v1/dataset-versions/{version}/preview?limit=51").status_code == 422


def test_storage_failure_and_registration_rollback(
    environment: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, headers, storage, engine, _ = environment

    def fail(*args: object, **kwargs: object) -> None:
        raise StorageError("synthetic sensitive storage path")

    with monkeypatch.context() as patch:
        patch.setattr(storage, "put_parquet", fail)
        response = upload(c, headers)
        assert response.status_code == 503
        assert "sensitive" not in response.text

    def fail_audit(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("synthetic transaction error")

    monkeypatch.setattr(AuditRepository, "create", fail_audit)
    assert upload(c, headers).status_code == 503
    user = UUID(c.get("/api/v1/me").json()["user"]["id"])
    with engine.connect() as db:
        assert (
            db.execute(
                sa.select(sa.func.count())
                .select_from(s.datasets)
                .where(s.datasets.c.owner_id == user)
            ).scalar_one()
            == 0
        )


def test_public_metadata_preview_but_no_mapping_write(environment: tuple) -> None:
    c, headers, storage, engine, app = environment
    output = io.BytesIO()
    pq.write_table(pa.table({"user_id": [1], "arm": ["A"], "outcome": [0]}), output)
    output.seek(0)
    stored = storage.put_parquet(output, classification=Classification.EXPERIMENTAL)
    with engine.begin() as db:
        dataset = db.execute(
            s.datasets.insert()
            .values(name="synthetic fixture public", source="public", classification="experimental")
            .returning(s.datasets.c.id)
        ).scalar_one()
        version = db.execute(
            s.dataset_versions.insert()
            .values(
                dataset_id=dataset,
                version=1,
                storage_uri=stored.storage_uri,
                sha256=stored.reference.sha256,
                row_count=1,
                schema={"user_id": "int64", "arm": "string", "outcome": "int64"},
            )
            .returning(s.dataset_versions.c.id)
        ).scalar_one()
    with TestClient(app, base_url=ORIGIN) as anonymous:
        assert anonymous.get(f"/api/v1/datasets/{dataset}").status_code == 200
        assert anonymous.get(f"/api/v1/dataset-versions/{version}/preview").status_code == 200
    assert (
        c.put(
            f"/api/v1/dataset-versions/{version}/mapping", json=MAPPING, headers=headers
        ).status_code
        == 404
    )


def test_concurrent_upload_budget_and_release(
    environment: tuple, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    c, headers, storage, _, app = environment
    entered = Event()
    release = Event()
    original = storage.put_parquet

    def delayed(*args: object, **kwargs: object) -> object:
        entered.set()
        assert release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(storage, "put_parquet", delayed)
    with TestClient(app, base_url=ORIGIN) as second, ThreadPoolExecutor(max_workers=1) as pool:
        second.cookies.update(c.cookies)
        pending = pool.submit(upload, c, headers)
        try:
            assert entered.wait(10)
            response = upload(second, headers)
            assert response.status_code == 429
            assert response.headers["Retry-After"] == "1"
        finally:
            release.set()
        assert pending.result(timeout=10).status_code == 201
    monkeypatch.setattr(storage, "put_parquet", original)
    assert upload(c, headers).status_code == 201


def test_preview_truncation_and_duplicate_content_isolation(environment: tuple) -> None:
    c, headers, _, _, app = environment
    content = b"id,arm,outcome,note\n1,A,1," + b"x" * 600 + b"\n"
    first = upload(c, headers, content).json()
    preview = c.get(f"/api/v1/dataset-versions/{first['version']['id']}/preview").json()
    assert preview["truncated_cells"] is True
    assert len(preview["rows"][0]["note"]) == 512
    with TestClient(app, base_url=ORIGIN) as other:
        other_headers = sign_in(other)
        second = upload(other, other_headers, content).json()
        assert first["version"]["sha256"] == second["version"]["sha256"]
        assert first["dataset"]["id"] != second["dataset"]["id"]
        assert (
            other.get(f"/api/v1/dataset-versions/{first['version']['id']}/preview").status_code
            == 404
        )


def test_openapi_upload_and_typed_contracts(environment: tuple) -> None:
    c, _, _, _, _ = environment
    schema = c.get("/api/v1/openapi.json").json()
    operation = schema["paths"]["/api/v1/datasets/uploads"]["post"]
    body = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert body["required"] == ["file", "name", "classification"]
    assert body["properties"]["file"]["format"] == "binary"
    assert operation["responses"]["201"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "UploadResult"
    )
    assert "schema" in schema["components"]["schemas"]["VersionInfo"]["properties"]

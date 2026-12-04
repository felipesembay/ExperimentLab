# Content-addressed Parquet storage (T2.5)

Implemented on 2026-12-04 per [ADR-0004](../decisions/ADR-0004-storage.md).
`experimentlab_api.storage` provides one `ObjectStorage` protocol and local/S3
adapters. Storage takes already-converted Parquet streams; CSV conversion,
row/column validation and upload endpoints remain T2.7. No bucket, cloud account
or public object is created by this implementation.

## Contract and content identity

`put_parquet(binary_stream, classification=Classification.SYNTHETIC)` consumes the
stream from its current position without closing it. It copies in 1 MiB chunks to
a private temporary file, enforces the byte limit, hashes SHA-256 and validates
Parquet metadata using PyArrow. Original bytes/rows are never rewritten or cleaned.
The returned frozen `StoredObject` includes the `ParquetRef`, URI, byte count and
metadata row count. Classification is mandatory: experimental, observational or
synthetic. Keys include the label, so synthetic objects are explicitly named:

```text
datasets/synthetic/sha256/ab/<64-lowercase-hex-digest>.parquet
```

`ParquetRef` accepts only a canonical SHA-256 digest and Classification enum;
callers cannot supply object keys, filenames, URLs or paths. Content identity is
the exact serialized bytes, not equivalence of table rows. Classification creates
separate namespaces even for identical bytes. URIs are `local://<key>` or
`s3://<configured-bucket>/<key>`; no absolute machine path enters DB metadata.

`open_parquet(ref)` returns a context manager yielding a seekable, verified binary
snapshot at offset zero. Bytes are fully downloaded/copied and SHA-256-verified
before the caller receives them. Metadata is validated again. Streams/tempfiles
close even on errors or consumer exceptions. Memory usage is bounded by chunks;
temporary disk must accommodate the object. A source mutated externally while
being read cannot change the verified snapshot after it is yielded.

Validation covers file metadata, with bounded Thrift strings/container counts;
it does not scan every data page or establish statistical/data-quality validity.
It does not enforce row/column upload quotas or convert to zstd; T2.7 and existing
silver writers supply those policies. Object names never imply a dataset license
or permission to redistribute its contents.

## Local adapter

`LocalObjectStorage(root)` uses a private staging directory under its root,
fsyncs the complete temporary file, and publishes with an exclusive hard link on
the same filesystem. An existing destination is verified, never overwritten.
Corruption raises an error, including on a duplicate write; no automatic repair
hides it. Successful publication fsyncs the directory. Failed puts clean staging
files; a crash can leave an unpublished staging file for operator cleanup.

Symlinks inside the namespace are rejected, and reads require a regular file
using no-follow/nonblocking opens, preventing FIFO hangs. Root configuration is
trusted; its directory must be writable only by the service/administrator. These
checks do not sandbox hostile concurrent writers with the same OS identity.
Atomic hard links, directory fsync and no-follow flags target the project's
Linux/container filesystem; use a filesystem that supports those operations.

## S3 adapter

`S3ObjectStorage(client, bucket)` accepts an injected compatible client. It uses
`PutObject` with `If-None-Match: *`, private-by-default requests (no public ACL),
explicit Parquet content type, classification/SHA-256 metadata and Content-MD5
for transport integrity. MD5 is not the content address; SHA-256 is authoritative.
ETag and claimed metadata are never treated as proof of file integrity.

A 412 verifies the existing object bytes for idempotence. A 409 conflict, or an
object removed between the 412 and GET, retries the conditional write at most
three times. There is no unconditional overwrite fallback. SDK network retries
are separately bounded. Missing object, bucket/permission errors, corrupt data,
truncated streams and oversized streams are explicit errors; none triggers local
fallback or returns partial data. Response bodies always close, including when
the advertised Content-Length is wrong. Actual streamed bytes enforce the limit.

The provider must support conditional PutObject, GetObject and Content-MD5.
Compatibility is validated against the official SDK contract here, not certified
for every S3 vendor. Verify a chosen provider before T2.20 deployment. Buckets,
permissions, TLS, encryption-at-rest and retention are operator configuration;
no administrative provisioning, signed public URL or delete/GC API is provided.

## Configuration and optional dependencies

`build_storage(StorageSettings())` selects local when all S3 fields are empty.
Explicit but incomplete S3 settings fail instead of silently using local storage.
Construction is opt-in; importing/starting the HTTP API does not open storage.

| Environment setting | Default / purpose |
|---|---|
| `EXPERIMENTLAB_OBJECT_DIR` | `data/objects` (gitignored) |
| `EXPERIMENTLAB_STORAGE_MAX_BYTES` | 134217728 (128 MiB); configurable 1 byte–1 GiB |
| `S3_BUCKET` | Existing private bucket; enables S3 |
| `S3_ENDPOINT_URL` | Optional HTTP(S) endpoint, no embedded credentials/query/fragment |
| `S3_REGION` | `us-east-1` |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Both or neither; secret settings |

Absent explicit credentials, S3 uses the SDK credential provider chain (for
example an operator-configured workload role). Explicit test credentials prevent
metadata-service lookups in tests. Non-default endpoints use path addressing;
requests use SigV4, 5-second connect and 30-second read timeouts. Production
endpoints should use HTTPS; HTTP exists for local S3-compatible services.

```bash
uv sync --frozen                                     # dev includes SDK/Stubber tests
uv sync --package experimentlab-api --no-dev          # local runtime, no SDK required
uv sync --package experimentlab-api --extra s3 --no-dev
```

Boto3/botocore stay in the API's optional `[s3]` extra; dev selects that extra for
official `Stubber` tests. The engine imports neither SDK (enforced by import-linter).
SDK modules are lazily imported by the factory and the local backend works without
them. PyArrow is already installed by the engine; no duplicate parser is added.

The SDK requires `python-dateutil < 3`: the unified workspace lock changes
`python-dateutil` from 4.0.0 to 2.9.0.post0, replacing its tzdata dependency with
six. Existing NumPy/SciPy/pandas/statsmodels versions and core source remain
unchanged. The full regression gate is rerun with this resolved environment;
no unsupported dependency override or statistical tolerance change is used.

T2.7 consumes this contract through [authenticated upload/preview services](uploads.md),
which authorize before reads, validate full input structure/decoded budgets, convert
to clean zstd Parquet and register actor-scoped metadata/audit transactionally.

## Authorization, lifecycle and verification

Storage is an internal adapter, not a tenant API. Services must first load an
authorized dataset/version through T2.3 repositories and derive its reference.
A hash/URI is not an access capability. Shared content may be referenced by
several users, so account deletion must not blindly unlink a digest. Reference
counting, orphan cleanup and retention require later lifecycle services; no
transaction is claimed across PostgreSQL and object storage. Publication before
DB registration can leave an orphan after rollback; retrying the same bytes is
idempotent. Cookie Cats redistribution restrictions remain in effect.

`uv run pytest apps/api/tests/test_storage.py` uses only synthetic Parquet and the
official botocore Stubber, with no cloud/network calls. Tests cover byte-identical
round trips, concurrent publication, corruption, limits, invalid input cleanup,
symlink/FIFO rejection, immutable read snapshots, S3 conditional-write races,
closed/truncated response bodies, permission/network failures, safe settings and
the local backend with the SDK unavailable. Deployment interoperability remains
separate from these unit/contract tests.

Sources: [S3 PutObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/put_object.html),
[S3 GetObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html),
[Stubber](https://docs.aws.amazon.com/botocore/latest/reference/stubber.html),
[PyArrow ParquetFile](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html).

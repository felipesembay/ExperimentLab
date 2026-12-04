# Upload, preview and column mapping (T2.7)

Implements FR-DAT-01/03/04 and dataset-change audit records from FR-TRK-03.
Dependencies T2.5/T2.6 are DONE. See [storage](storage.md),
[authentication](authentication.md) and [repositories](repositories.md).
No statistical method or quality decision is introduced in this task.

## HTTP contracts

All paths below are under `/api/v1`. Session cookies and no-store responses follow
T2.6. Upload/mapping mutations require a signed-in user, allowed Origin and current
X-CSRF-Token. Anonymous users can read public metadata; the operator-configured
curated demo owner is also exposed through a read-only actor. A UUID/checksum does
not grant access: ownership is checked before an object is opened.

| Method | Path | Contract |
|---|---|---|
| POST | `/datasets/uploads` | Multipart `file`, `name`, `classification`, optional `license`; 201 with `dataset` and `version` |
| GET | `/datasets?limit=50&offset=0` | Public plus own datasets; anonymous curated demo policy applies |
| GET | `/datasets/{identifier}` | Authorized dataset and version metadata; no storage URI |
| GET | `/dataset-versions/{identifier}/preview?limit=20` | First rows, normalized schema, classification and display flags; limit 1–50 |
| PUT | `/dataset-versions/{identifier}/mapping` | Validate explicit column roles, append immutable mapping; 201 with mapping ID |
| GET | `/dataset-versions/{identifier}/mapping?limit=50&offset=0` | Authorized mapping records, including IDs for future analysis runs |

List limits are 1–100 and offsets nonnegative. Lists use stable repository ID order;
clients must not interpret list order as recency. Uploaded datasets currently have
one version per new dataset. Replacement/version-append upload is not provided.

The upload form accepts exactly one file and at most three text fields (4096 bytes
per field); duplicate/unknown keys are rejected. A name (1–200 characters) and
explicit classification (`experimental`, `observational`, `synthetic`) are required.
License is optional, at most 500 characters. Source is derived by the service:
synthetic classification always means synthetic source and storage namespace;
other uploads use source `upload`. The API cannot determine whether a user's
classification accurately describes the study design; quality checks do not prove
randomization. Clients must label synthetic datasets consistently.

Accepted extensions/MIME types:

- `.csv`: `text/csv`, `application/csv`, `application/octet-stream`.
- `.parquet`: `application/vnd.apache.parquet`, `application/octet-stream`.

Suffix matching is case-insensitive; paths, NUL and filenames over 255 characters
are rejected. Original filenames never become object paths and are not persisted.
Type/encoding/structure are validated by the parser; MIME/extension alone is not
trusted. Compressed CSV archives, Excel, JSON and directory datasets are excluded.

OpenAPI includes the binary multipart request and typed dataset/version/preview/
mapping response models for the future generated TypeScript client. Errors use
RFC 9457 without submitted values, raw rows, filenames or library error messages:
400 malformed multipart; 401 anonymous mutation; 403 Origin/CSRF; 404 missing or
foreign resources/public mapping writes; 413 configured limits; 415 unsupported
file type; 422 schema/encoding/mapping validation; 429 rate/capacity limits;
503 database/storage failure. T2.6 rate limits still apply.

## Bounded ingestion

| Setting | Default | Scope |
|---|---:|---|
| `MAX_UPLOAD_MB` | 20 MiB | Uploaded file bytes, independently of multipart envelope |
| `MAX_UPLOAD_ROWS` | 200000 | Data rows |
| `MAX_UPLOAD_COLUMNS` | 128 | Flat columns |
| `MAX_UPLOAD_CELLS` | 2000000 | Rows × columns |
| `MAX_UPLOAD_CELL_BYTES` | 65536 | UTF-8 bytes per string value |
| `MAX_UPLOAD_DECODED_BYTES` | 67108864 | CSV string bytes / declared Parquet row-group bytes / decoded Arrow bytes |
| `MAX_UPLOAD_CONCURRENT` | 1 | Simultaneous upload pipelines per application instance/process (range 1–4) |

The entire request is staged privately **after authentication**, with an actual
streamed-byte cap of file limit + 64 KiB for the multipart envelope. This works
without Content-Length and does not trust a dishonest header. Oversized envelopes
are rejected before the multipart parser creates file spools. Request staging and
multipart files close on success, validation errors, disconnects and exceptions.
Mapping JSON is similarly capped at 64 KiB before parsing. A busy upload slot gives
429, Retry-After: 1; the slot is released on every exit. These limits multiply with
API replicas. HTTP server/proxy timeouts and disk quotas are deployment controls.

CSV is comma-delimited, with quoted commas/newlines supported. Only strict UTF-8
or UTF-8 BOM is accepted. Empty datasets, blank/ragged records, invalid encoding,
NUL values, empty/ambiguous normalized headers and malformed quotes are rejected.
Header names are normalized using the existing engine `snake_case` utility;
collisions are errors, not silently renamed duplicates. Original headers have a
512-byte cap and normalized names a 128-character cap. Renames are recorded in
private version provenance, together with converter version, input format,
classification and stored size.

CSV inference is column-wide and conservative: canonical signed integers within
int64 become integers, finite decimal/exponent columns may become float64, exact
lowercase true/false become booleans; other columns remain strings. Leading-zero
identifiers, oversized integer-only columns and mixed numeric columns containing
integers beyond the exact float range remain strings. Empty fields become null;
text such as NA/null remains literal text. CSV spelling/formatting is not retained
for values converted to numbers; Parquet carries the resulting typed values.
No rows, duplicates, assignments, missing outcomes or outliers are cleaned away.

Parquet requires PAR1 magic and valid unencrypted metadata, bounded Thrift strings/
containers, no more than 1024 row groups, declared row/column/cell/decoded limits,
and flat null/bool/integer/float/string/date/timestamp types. Nested, binary,
decimal and extension columns are rejected. Decoding uses small batches without
Arrow worker threads, validates arrays and enforces cumulative Arrow/string bounds,
including dictionary expansion. Untrusted schema/field metadata is removed before
writing a clean schema; timestamps retain their type/timezone. Converted data is
written as zstd Parquet; the **stored bytes** receive the T2.5 SHA-256 address.
The existing storage byte cap also applies to the converted output.

These are parser/application budgets, not an OS hard memory sandbox. Native Arrow
can allocate a batch before its decoded size is checked, and Python/container
memory overhead is additional. Deployment must size memory, restrict processes,
set HTTP deadlines and monitor temporary disk. No hard CPU/memory isolation claim
is made for hostile native-parser inputs.

## Display safety and statistical fidelity

Stored analysis values are never escaped as spreadsheet formulas. The JSON preview
is explicitly `display_only: true` and `spreadsheet_strings_escaped: true`:
formula-like string prefixes (=, +, -, @, tabs/newlines, whitespace-prefixed formulas
and full-width variants) receive a leading apostrophe for display/copy. Strings
are truncated at 512 characters (`truncated_cells` reports this). Nonfinite floats
appear as null because JSON has no NaN/Infinity; integers outside JavaScript's exact
integer range appear as strings. Stored Parquet values remain unchanged by these
presentation conversions. HTML rendering must use text escaping, never raw HTML.

This endpoint returns JSON, not CSV. Spreadsheet escaping is not a universal
spreadsheet export guarantee, especially after saving/reopening a workbook. T2.11
must use a real CSV writer, escaping/quoting every exported cell and testing its
spreadsheet policy; it must not export raw uploaded text by joining strings.

## Mapping and transactions

Example normalized mapping:

```json
{
  "user_id": "user_id",
  "treatment": "arm",
  "outcomes": ["outcome"],
  "treatment_labels": {"A": "control", "B": "treatment"}
}
```

All referenced columns must exist in that version's stored normalized schema.
Unit/treatment/outcome roles are distinct; outcome lists cannot contain duplicates
or double as pre-treatment covariates/metrics. Optional timestamp, revenue,
session_id, cluster_id, covariates and pre_experiment_metrics are retained.
Treatment labels declare at least two distinct arms, with bounded keys/values;
values/quality are not inferred from the dataset. Unmapped/invalid observed arms,
missing assignments and impossible outcomes remain for DQ-01…12 in T2.9. Missing
optional roles do not imply that an unavailable quality check passed. A mapping
is not proof of randomization, metric validity or pre-treatment measurement.

PUT intentionally appends a new mapping identity on every request (including an
identical retry); it does not overwrite a row referenced by a past run. Clients
must keep the returned ID and not assume idempotency/latest-by-list-order.
Public/curated mappings are read-only and will be seeded by trusted T2.21 ingestion;
custom mapping writes require an owned upload. No public workspace is mutated.

Upload publication precedes a single transaction for dataset/version/audit;
mapping insertion and its audit are likewise atomic. Storage failure creates no
metadata; database/audit failure rolls all metadata back. A DB failure after object
publication can leave an orphan content object. It is not deleted blindly because
other owners may share the digest; checksums never bypass owner scopes. Object
reference counting/GC, deletion and retention remain lifecycle work for NFR-06/M2.
Raw upload staging is temporary; only converted Parquet persists. Dataset rows,
credentials, filenames and body content are absent from request logs.

## Verification and references

Synthetic unit/property and real-runtime-role HTTP tests live in
`apps/api/tests/test_dataset_conversion.py` and
`apps/api/tests_db/test_dataset_http.py`. They cover parsing/types/Unicode,
normalization collisions, malformed/binary fuzz inputs, compressed expansion and
structural bounds; checksum round trips, formula storage/display separation,
JSON numeric limits, multipart/stream caps, concurrency/release, missing/foreign
404 before storage access, public reads, mutation denial, immutable mapping IDs,
audits/rollback and typed OpenAPI. No real data or external S3 account is used.

Run `TEST_DATABASE_URL=<disposable local PostgreSQL admin URL> make check`.
Exact commands/results are recorded in [HANDOFF.md](../../HANDOFF.md).

Primary references checked 2026-12-04:
[Arrow ParquetFile](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html),
[OWASP CSV injection](https://community.owasp.org/attacks/CSV_Injection).
Multipart limits and cleanup were also verified in the installed Starlette
`formparsers.py`/`requests.py`; python-multipart 0.0.34 is the tested dependency floor.

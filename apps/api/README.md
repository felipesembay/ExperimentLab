# ExperimentLab API

T2.1 provides the HTTP application shell. T2.2 adds PostgreSQL metadata, Alembic
migrations, locked-plan protection and audit permissions. Power endpoints are implemented in T2.8; analysis-run endpoints are implemented in T2.9.
T2.3 supplies [actor-scoped repositories](../../docs/architecture/repositories.md)
for all twelve metadata resources.
T2.4 adds the [durable queue and worker](../../docs/architecture/jobs.md).
Run `make worker` with runtime database credentials after applying migrations.
T2.5 supplies [local/S3 Parquet storage](../../docs/architecture/storage.md); local
is the default, and the S3 SDK is an optional API extra. Upload endpoints are implemented in T2.7 below.

T2.6 adds [authentication and sessions](../../docs/architecture/authentication.md):
Argon2id credentials, persistent opaque sessions, CSRF/Origin checks, durable rate
limits and a read-only demo workspace. Configure DATABASE_URL, a random SESSION_SECRET,
CORS_ALLOWED_ORIGINS and cookie security before using auth routes. Local HTTP requires
SESSION_COOKIE_SECURE=false explicitly; secure cookies remain mandatory in dev/demo.
Fetch `/api/v1/auth/csrf`, register/login with Origin and X-CSRF-Token, then use the
new login CSRF token for mutations. See the linked HTTP contract and deployment limits.

T2.7 adds [upload, preview and mapping](../../docs/architecture/uploads.md):
`POST /datasets/uploads` (multipart file/name/classification/optional license),
`GET /datasets`, dataset detail, bounded version previews and immutable column
mapping records. Prefix all routes with `/api/v1`; use auth cookies/Origin/CSRF
for mutations. Limits are in .env.example; default CSV/Parquet cap is 20 MiB,
200000 rows and 128 columns with additional cell/decoded/concurrency budgets.
Preview is display-only; stored data is not formula-escaped or quality-cleaned.

T2.8 provides [prospective power endpoints](../../docs/architecture/power-api.md):
`POST /power/two-proportions`, `/power/two-means`, `/power/multi-arm`, `/power/curve`
and `/power/duration`, all under `/api/v1`. Visitors can calculate using a pre-auth
CSRF session; signed-in users use their current session. Exact Origin, CSRF and
rate limits apply; computation does not create business records. Typed responses
preserve engine results, warnings and assumptions. See the linked support bounds.

T2.9 adds [durable analysis runs](../../docs/architecture/analysis-runs.md):
`POST /api/v1/experiments/{identifier}/runs` returns 202, then
`GET /api/v1/runs/{identifier}` polls quality/frequentist results. The worker CLI
registers analysis.run. API/worker must share an explicit EXPERIMENTLAB_GIT_SHA,
exact EXPERIMENTLAB_LOCK_PATH and immutable source/dependency build. No metadata
is committed by calculation children; publication is fenced and atomic. Creation/
locking of experiment plans and complete decision rules remain T2.10.

From the repository root:

```bash
uv sync --frozen
make api
# Or load a local environment file explicitly:
uv run --env-file .env uvicorn experimentlab_api.main:create_app --factory --no-access-log
# Configure a disposable PostgreSQL test cluster before running tests:
# See docs/architecture/database.md, then export TEST_DATABASE_URL.
make test-api
```

The server binds to `127.0.0.1:8000` by default:

| Route | Contract |
|---|---|
| `/api/v1/health` | Process liveness (`{"status":"ok"}`); no database readiness claim |
| `/api/v1/version` | Installed API and engine versions, optional build commit |
| `/api/v1/openapi.json` | OpenAPI schema, including problem response schemas |
| `/api/v1/docs` | Interactive Swagger documentation |

Settings use `EXPERIMENTLAB_ENV` (`local`, `dev`, `demo`),
`EXPERIMENTLAB_LOG_LEVEL`, and optional `EXPERIMENTLAB_GIT_SHA` (7–40 lowercase hex
characters). An unset/empty commit is reported as `null`; runtime code does not
shell out to Git. Dotenv loading is opt-in; importing the package has no side effects.

Each request receives a server-generated UUID in `X-Request-ID`. Errors use
`application/problem+json` with `type`, `title`, `status`, `detail`, `instance`
(a request UUID URN), and `request_id`. HTTP exception headers such as
`WWW-Authenticate` and `Allow` are preserved. Validation errors omit submitted
values, and unexpected failures return a generic 500 response.

Structlog writes JSON to stdout using an allowlist: event, severity, UTC timestamp,
request ID, HTTP method, route template, response status and elapsed milliseconds.
Bodies, headers, query strings, raw URLs and exception messages are omitted. Use
`--no-access-log` to keep uvicorn's separate raw-URL access logger disabled.
Request IDs are for diagnostics, not authentication. Startup and server lifecycle
messages from uvicorn retain its native format.

Dependencies are isolated in this workspace member: FastAPI (HTTP/OpenAPI),
uvicorn (ASGI server), pydantic-settings (validated environment configuration),
structlog (structured logs), argon2-cffi (password hashing), email-validator
(credential email validation, without deliverability lookups), and python-multipart
(bounded multipart parsing). HTTPX is a development dependency for API tests.
Core engine dependencies and statistical implementations are unchanged.

Database setup, roles, migration commands and test configuration:
[database.md](../../docs/architecture/database.md). The API does not automatically
connect to a database or run migrations on startup. `make test-api` includes
the real PostgreSQL migration tests and fails if the test database is unavailable.

Implementation references: [FastAPI error handlers](https://fastapi.tiangolo.com/tutorial/handling-errors/),
[Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/),
[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

Experiment lifecycle, hash locks, plan diffs, audit and versioned decision endpoints:
[experiments](../../docs/architecture/experiments.md). Apply Alembic head 0006.

Owner-scoped run history, side-by-side comparison, exact replay and bounded
JSON/CSV/Markdown attachments: [run history](../../docs/architecture/run-history.md).


## Local containers (T2.19)

Root Compose uses a shared locked non-root API/worker image, separate migration
credentials, file-backed runtime/session secrets, persistent database/objects and
an exact trusted gateway peer. No direct API/database host port. See
[Compose operation](../../docs/architecture/compose.md) for startup, readiness,
proxy rules and isolated container tests. Native invocation remains supported.

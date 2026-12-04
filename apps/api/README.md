# ExperimentLab API

T2.1 provides the HTTP application shell. T2.2 adds PostgreSQL metadata, Alembic
migrations, locked-plan protection and audit permissions. Authentication, uploads
and analysis endpoints follow in the remaining Phase 2 tasks.
T2.3 supplies [actor-scoped repositories](../../docs/architecture/repositories.md)
for all twelve metadata resources; authentication wiring remains T2.6.
T2.4 adds the [durable queue and worker](../../docs/architecture/jobs.md).
Run `make worker` with runtime database credentials after applying migrations.
T2.5 supplies [local/S3 Parquet storage](../../docs/architecture/storage.md); local
is the default, and the S3 SDK is an optional API extra. Upload endpoints remain T2.7.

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
structlog (structured logs). HTTPX is a development dependency for API tests.
Core engine dependencies and statistical implementations are unchanged.

Database setup, roles, migration commands and test configuration:
[database.md](../../docs/architecture/database.md). The API does not automatically
connect to a database or run migrations on startup. `make test-api` includes
the real PostgreSQL migration tests and fails if the test database is unavailable.

Implementation references: [FastAPI error handlers](https://fastapi.tiangolo.com/tutorial/handling-errors/),
[Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/),
[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

# Local Compose and container E2E (T2.19)

Acceptance defined before implementation. Dependencies T2.15–T2.18 DONE.

- Reproducible locked API/worker image (same source/build/lock), non-root web image
  with actual method docs/static assets. No dev dependencies in runtime images.
- Compose starts PostgreSQL16, one-shot role bootstrap/Alembic migration, API,
  worker and web. A small same-origin gateway routes `/api` directly to API and
  pages to Next; no database/API/web port is exposed separately. Only loopback
  gateway port is published. Local HTTP cookies only; no deployment/TLS claim.
- Generated local secret files outside Git/build context, never default shared
  credentials. Explicit actual Git SHA. Migration credentials never reach API or
  worker; restricted LOGIN inherits only experimentlab_app. Idempotent setup;
  upgrades do not drop data. Named DB/object volumes survive service restarts.
- Resolve the trusted gateway peer at API startup; overwrite incoming forwarded
  headers at the gateway. Never trust arbitrary client X-Forwarded-For or `*`.
  API startup and gateway dependency order must avoid a readiness cycle.
- Container startup/readiness and actual jobs tested, plus synthetic upload,
  quality/inference, history/replay/export, documentation and auth isolation via
  Playwright. Existing security/statistical tolerances remain unchanged.
- Isolated E2E runner owns a random Compose project/secrets/volumes, builds actual
  images, preserves safe failure artifacts and removes only its own test stack.
  Test-only higher request limits/reset are isolated from normal Compose defaults.
- CI adds container E2E with managed Chromium; retains engine/API/web quality gates
  and publishes failure artifacts. No remote push, cloud service or deployment.

## Local operation

Requires Docker Engine and Compose v2, plus Python3 for initial secret generation.
No host Python/Node dependencies or cloud account are needed to run the containers.
From the repository root:

```bash
python3 scripts/compose_setup.py
export EXPERIMENTLAB_GIT_SHA="$(git rev-parse HEAD)"
docker compose up --build --wait
# http://localhost:8080 (empty workspace; create an account locally)
docker compose down
```

The v2 standalone CLI `docker-compose` is equivalent and is used automatically by
the E2E runner when the Docker CLI plugin is unavailable. `COMPOSE_PORT=8090` changes
the loopback port and matching allowed Origins. The setup command preserves existing
secrets and does not touch `.env`; it creates3 random files in `.local/compose/`.
The directory is0700; file-backed Compose secrets are0444 to support non-root
containers, inaccessible to other host users through the private parent directory.
Git and Docker contexts exclude these files, nested `.env` and dataset files.

The database and object volumes persist across `down`/`up` and service restarts.
Keep their original secret files when reusing them; regenerating passwords is not
a password-rotation workflow. No curated or real data is seeded (T2.21). Git SHA
identifies actual HEAD; existing source hashes separately capture uncommitted code.
API/worker share one locked image. The Python3.12 runtime contains no dev/S3 extras;
Node22/pnpm11 build emits standalone runtime with fonts, static assets and traced
method documents in their original monorepo-relative layout.

## Services, readiness and proxy boundary

- `db`: PostgreSQL16, internal backend network and persistent data volume. Only the
  migration service receives its administrator password.
- `migrate`: one-shot bootstrap/group verification, restricted LOGIN creation and
  Alembic upgrade. Existing privileged/unexpected runtime memberships fail closed.
  No automatic downgrade/drop. API/worker require its successful completion.
- `api`: non-root, read-only root with bounded temporary storage; only runtime DB
  password and session secret. Readiness checks HTTP liveness plus real runtime
  SELECT access to application schema. Upload object volume writable by API.
- `worker`: same image/user/build/lock/secrets, read-only object mount; process
  starts after migration. Compose reports its process running, not an independently
  measured worker heartbeat. Actual job readiness/recovery is verified by E2E.
- `web`: non-root standalone Next server, no DB/auth secrets or direct API network.
- `gateway`: non-root read-only Nginx, bounded temporary paths; pages route to Next,
  `/api` directly to API. Only its loopback8080 is published. Frontend, ingress and
  backend networks limit direct access; internal services have no host ports.

Gateway overwrites X-Forwarded-For/Proto and drops other forwarded-client headers.
API discovers the gateway's exact IPv4 peer(s) through Docker DNS at startup and
passes only those to Uvicorn. Arbitrary incoming forwarded values and wildcard
trust are not used. Gateway starts after the API process starts and web is healthy;
API discovery waits for its DNS address, preventing a circular health dependency.
Gateway health checks both public page and API routes. Restart the API together
with a recreated gateway so the trusted address list is refreshed. Local Docker
NAT may group clients behind the host address; Internet-facing proxy/TLS topology
still belongs to T2.20. Secure cookies remain required outside local mode.

## Container E2E and CI

```bash
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web exec playwright install --with-deps chromium
PAGES_E2E_CHANNEL=chromium python3 scripts/check_compose_e2e.py
# Or make compose-e2e (Chrome default locally; env can select Chromium).
```

Runner creates a random `experimentlab-e2e-*` project, temporary secrets, an empty
Compose env file (never the user's `.env`) and separate named volumes. It builds
API/web/gateway, runs `up --wait`, verifies repeated migrations and runtime DB
restrictions, then tests both forged-header rejection and distinct real-client
IP rate buckets. The test override raises only request/login quotas in this
owned test project. Auth counters reset between independent specs in its own DB.
Normal Compose retains production application limits; no statistical test is
relaxed. Existing11 page E2E run against images, plus1 Compose-specific test:
stop worker, enqueue a synthetic analysis, restart DB/API, retain session/job,
start worker and complete using persisted objects/seed/results.

`finally` collects redacted logs to `test-artifacts/compose/services.log` and removes
only that random project's containers/networks/volumes. Playwright screenshots
contain only synthetic test content. Local code/dependency build caches and other
Docker services are preserved. Runner supports Docker Compose plugin or v2
standalone and an available Buildx builder; legacy local builds are a fallback
when Buildx is absent. CI explicitly installs Buildx and managed Chromium.

CI retains engine reference/MC/API coverage and web lint/types/unit/build/OpenAPI
checks. A dependent `compose-e2e` job runs the actual images and uploads only
failure logs/screenshots with7-day retention. Official actions were updated away
from the old Node20 runners; uv stays pinned0.11.7 for the locked build tooling.
No image push, registry credentials, cloud provisioning or deployment is included.
The workflow is validated locally; a remote GitHub run requires publication.

Primary implementation references: [Compose startup](https://docs.docker.com/compose/how-tos/startup-order/),
[uv Docker](https://docs.astral.sh/uv/guides/integration/docker/),
[Uvicorn proxy middleware](https://github.com/encode/uvicorn/blob/master/uvicorn/middleware/proxy_headers.py).
Exact commands/results and remaining boundaries are in HANDOFF.md.

# Public demonstration deployment (T2.20)

Acceptance defined before implementation. Dependency T2.19/ADR0007 DONE. Owner
requested T2.20 and explicitly authorized using local Vercel authentication to
inspect api.vercel.com and publish on Hobby, without paid services (2026-12-04).

- Deploy the actual Next frontend and existing Python statistical engine/API/jobs,
  not placeholder/static substitutes. Keep numeric methods/tolerances unchanged.
- HTTPS, Secure/HttpOnly same-origin session cookies, exact Origin/CSRF checks,
  authenticated forwarding of real client IP and no backend proxy bypass.
- Durable PostgreSQL and object storage; no raw uploads on ephemeral container
  disk represented as persistent. Migration owner credentials never reach runtime.
- Demo exposes explicit capabilities, conservative workload/storage/rate limits,
  closed registration/uploads unless deliberately enabled with durable storage,
  and no synthetic data represented as real. No paid compute/automatic upgrade.
- Provider hardware/monthly quotas and sleep limitations verified against current
  primary docs, with a fail-closed budget policy. No card/billing/subscription
  activation without separate explicit authorization.
- Repeat local deploy-container/TLS/forwarding/demo-capability checks; publish only
  a concrete validated configuration. Run deployed smoke before DONE. Record actual
  URLs and provider/account state, without tokens or secrets, in continuity docs.

## Provider verification (2026-12-04)

The original ADR0007 preferred Hugging Face CPU Basic. Current provider docs state
that creating Docker/Gradio compute Spaces requires a paid account subscription,
although CPU Basic has no hourly compute cost. This no longer satisfies a new
US$0 account setup without an existing qualifying subscription. No subscription
has been activated. Sources:
[Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview),
[pricing](https://huggingface.co/pricing).

Vercel Hobby remains a free non-commercial plan that pauses features at usage
limits rather than charging overage. Neon Free advertises no credit card,1GB
Postgres and5GB S3-compatible object storage per project. The latter may avoid an
R2 billing subscription, subject to actual account/endpoint verification. R2 has
included free usage but requires a subscription and can bill overages; do not
activate it automatically. Sources:
[Vercel Hobby](https://vercel.com/docs/plans/hobby),
[Neon pricing](https://neon.com/pricing),
[Neon storage](https://neon.com/blog/neon-free-plan-1-gb-per-project),
[R2 signup/billing](https://developers.cloudflare.com/r2/get-started/).

Render Free is an ADR-listed fallback:512MiB/0.1CPU, idle sleep after15min,750h
per month and ephemeral disk. Without a payment method, documented excess usage
suspends service/builds rather than charging. The combined API/worker image passed
the measured resource probe below; no general performance/RAM guarantee.
Do not use its expiring30-day database for durable demo state. Sources:
[Render free](https://render.com/docs/free),
[Render free resources](https://render.com/articles/from-side-project-to-production-scaling-your-first-app).

## Trust boundary and application limits

Vercel terminates browser HTTPS. `/api/v1/[...path]` is a Node route with a25-second
upstream deadline and no mutation retries. It forwards only the application session
cookies, Origin/CSRF and selected content headers. It sets a server-only shared
`EXPERIMENTLAB_PROXY_SECRET` plus the platform-overwritten client IP. Demo API checks
that secret before trusting the IP/scheme; unsigned direct requests are403, except
process health. Do not put the secret in `NEXT_PUBLIC_*`, query strings or browser
storage. Upstream HTTPS and the secret are mandatory when `VERCEL=1`.
[Vercel request headers](https://vercel.com/docs/headers/request-headers).

Demo registration and uploads are closed, including direct API calls. Existing
operator identities can sign in; anonymous users retain prospective calculations
and method docs. Curated data and its dedicated read-only workspace are T2.21.
`GET /api/v1/deployment` exposes actual capabilities/queue limits, never credentials.
Global admission uses a PostgreSQL transaction advisory lock, with defaults of2
queued/running jobs and20 total admitted jobs per rolling24h, across all owners.
Completed/failed jobs still consume the daily allowance. Each worker processes one
job at a time; one job per owner, existing hard deadlines and fenced publication
remain enforced. Native local limits remain unchanged.

Demo analyses accept at most100,000 rows and2,000 resamples. Simulations accept at
most1,000 replications and1,000,000 generated units in total. Exceeding these caps
returns413; queue/daily exhaustion returns429. No statistical method, parameter,
seed, tolerance or result is silently changed. These are admission bounds, not
performance guarantees for every accepted method/input. A failed/timed-out/OOM job
must remain failed, never a fabricated numerical result. Public bodies are capped
at4MiB by the Node proxy; native bodies allow21MiB including upload framing.

## Deployment configuration

1. Verify the Render workspace has no payment method and the service is Free.
   Use exactly one web service from `deploy/render.yaml`; no paid worker, disk or
   Render database. Autodeploy is explicitly off. The owner authorized this
   Render Free + Neon Free substitution on2026-12-04; actual deployment and smoke are complete (evidence below).
2. Create/verify a Neon **Free** project, preferably PostgreSQL16. Use a direct TLS
   connection for migrations, run `apps/api/sql/bootstrap_roles.sql` and
   `uv run alembic upgrade head` as a separately held migration owner, following
   database.md. Provision a restricted runtime LOGIN with membership only in
   `experimentlab_app`; verify it cannot create schema objects or mutate audit
   history. Neon-created administrative roles must not be used by API/worker.
   Managed role/trigger compatibility still requires an actual Neon smoke test.
3. Create a private Neon object bucket and branch-scoped credentials. Operator
   ingestion uses both `storage:read` and `storage:write` (idempotent verification needs reads); demo runtime can use `storage:read` while public
   uploads are closed. Map the provider endpoint/access key/secret to the existing
   `S3_*` configuration. Test exact-content reads and conditional/idempotent writes
   before seeding real public datasets. Never expose bucket credentials to Vercel.
   [Neon storage credentials](https://neon.com/docs/storage/authentication),
   [Neon storage quickstart](https://neon.com/docs/storage/get-started).
4. Set backend `DATABASE_URL` to the restricted runtime URL with
   `sslmode=verify-full` and a trusted root bundle (the public image has the system
   bundle at `/etc/ssl/certs/ca-certificates.crt`; provide `sslrootcert` explicitly
   when needed). Set `SESSION_SECRET` and the shared proxy secret to independent
   random values of at least32 characters. Public startup also requires exact
   HTTPS `CORS_ALLOWED_ORIGINS`, Secure cookies, explicit HTTPS S3 credentials,
   actual commit SHA and the shipped lock manifest. No migrations run at startup.
5. Build `deploy/Dockerfile` from the complete repository with
   `--build-arg EXPERIMENTLAB_GIT_SHA=<actual deployed commit>`. Render translates
   configured environment variables to build arguments; only the nonsecret build
   identity is referenced by the Dockerfile. Runtime user10001 supervises API and
   worker, stops both if either exits, and handles SIGTERM. No keep-awake pings.
   [Render Docker environment/build behavior](https://render.com/docs/docker).
6. Configure the Vercel project: Next framework, Node22, root `apps/web`, access to
   repository files outside that root for the authored method docs, frozen pnpm
   install and the pinned `packageManager` version in apps/web/package.json.
   Enable `ENABLE_EXPERIMENTAL_COREPACK=1`; verify pnpm11.10.0 in the actual build
   log. The provider default pnpm version must not rewrite the lockfile. Set only
   `EXPERIMENTLAB_API_ORIGIN=https://<actual Render origin>` and the shared proxy
   secret on the frontend; no database/session/S3 credentials. Keep secrets in the
   provider environment. The API origin is read at runtime. `.vercelignore` and
   `.dockerignore` exclude local credentials, environments and datasets.
   [Vercel package managers](https://vercel.com/docs/package-managers),
   [Vercel build settings](https://vercel.com/docs/builds/configure-a-build).
7. Set backend allowed origins to the actual stable frontend HTTPS URL, then run
   the deployed smoke below. A preview hostname needs its own exact origin; never
   allow wildcard Vercel subdomains. Sleep/cold starts can exceed the proxy deadline;
   show an unavailable state/retry safely. Do not add an external keep-awake service.

## Reproducible local resource probe

After building the current public image as `experimentlab-demo:local`, run against
an exclusively owned disposable local PG16 cluster:

```bash
# Supply TEST_DATABASE_URL only for the disposable cluster described in database.md.
PYTHONPATH=apps/api/tests_db uv run pytest -p conftest deploy/resource_check.py -s
```

The probe runs the actual API+worker image with512MiB RAM, no swap and0.1CPU,
computes a frequentist job from100,000 explicitly synthetic rows, checks publication
and provenance, checks actual HTTP health, and reads the cgroup memory peak. Its
local profile uses disposable PostgreSQL/read-only synthetic Parquet; it does not
claim public TLS/S3/provider validation. It cleans only its own generated container
and directory. A measured local pass is necessary evidence, not a general service
capacity benchmark. The first eager-import process layout was OOM-killed at512MiB;
worker numerical imports were subsequently moved into the isolated job child.
The original failure is retained in HANDOFF.md; no capacity test is skipped.

## Deployed smoke required before DONE

Verify actual provider Free/Hobby settings, origin URLs and resource caps. Confirm
HTTPS frontend/method docs/prospective calculations, Secure/HttpOnly session and
CSRF/Origin rejection, separate genuine-client rate buckets, forged proxy header
rejection and unsigned direct-backend rejection. Using an operator-controlled
synthetic account, enqueue one real job and verify worker publication, synthetic
label, exact commit/source/lock fingerprints and restart persistence in PostgreSQL
and object storage. Verify public sign-up/uploads403 and metadata limits, inspect
sleep/recovery without keep-alive traffic, and check no paid resources were created.
Remove only owned synthetic smoke data afterward. Record command/results and real
URLs in HANDOFF.md. The actual deployed smoke has now passed; see below.

## Actual provisioning progress (2026-12-04)

Owner confirmed Render Hobby/no card and authorized its CLI. Blueprint validates
against the actual workspace. Vercel project experimentlab is configured for
Node22/Next/monorepo; https://experimentlab-six.vercel.app is the deployed
production application. Neon is already Vercel-managed; direct project creation is
restricted, so the Marketplace free_v3 plan was explicitly selected, with no
frontend connection/env pull and Auth/Realtime disabled. Existing projects preserved.
The new database project is in Oregon (managed default PostgreSQL18.7); all six
Alembic revisions, verified TLS and restricted SQL runtime grants passed there.
Native regression still uses PG16. Neon S3 is unavailable in Oregon; a separate
free_v3 object project was created in Ohio, where the storage endpoint is enabled.
Its default database is unused and not polled. No paid resources created.

Final local image probe:100,000 synthetic rows, z-test job enqueued through the
actual container API and completed by its worker,512MiB/no swap/0.1CPU, cgroup peak
484,929,536 bytes (~462.46MiB), actual HTTP health/provenance checked,197.62s
including cold startup. Host Python3.12.13/image3.12.16 mismatch in an earlier
host-enqueue probe was correctly rejected; no fingerprint check was weakened.
This one workload does not establish capacity for every accepted method.

Actual private S3 contract passed against Ohio: application adapter conditional
publication/idempotency, exact-content reads and412 overwrite rejection; runtime
read-only credential reads successfully and receives403 on writes. Operator
credentials explicitly include both read/write scopes. Synthetic probe objects
were removed after verification. Migration owner and storage writer secrets are
kept locally outside Git/build contexts; neither is sent to application runtime.

## Deployed verification completed (2026-12-04)

Application commit2f73f54 is live on Vercel Hobby and one Render Free service
(https://experimentlab-api-df71.onrender.com), with autodeploy off and no card
confirmed by the owner. Vercel's actual build used pnpm11.10.0 and frozen install.
Production demo smoke in Chromium passed EN/pt-BR UI, authored method docs,
anonymous prospective power, closed registration/uploads, HTTPS/capabilities,
forged forwarding handling, Secure/HttpOnly/SameSite cookies and CSRF/Origin403.
A temporary200-row synthetic experiment completed through the public API/queue/
worker/private S3 path. After an actual Render restart and confirmed new worker
instance, its prior session/result and S3 preview persisted. Source/lock/commit/
dependency fingerprints match; the synthetic p-value agrees with the validated
engine under unchanged protocol rtol1e-10/atol1e-12. Owned temporary user/inputs/
job/unreferenced Parquet were cleaned; append-only audit preserved.

Application CI47467007287 passed engine, web and12-case Compose E2E. Public checks
did not use two distinct Internet egress IPs; independent-client quota behavior
is covered by real-PG and T2.19 gateway tests, and public forged-header checks
passed. Idle/free quota suspension remains expected; there is no keep-awake task.
Curated public data seeding is the separate next task T2.21. Detailed commands,
resource identities, actual managed PG18.7/native PG16 distinction and evidence:
HANDOFF.md. No paid resource/automatic upgrade was activated.

## T2.21 follow-up (2026-12-07)

Curated catalog and read-only saved reports are now published (frontenddf559ad).
Backend4b82212 runs a fresh supervisor per claimed job; this corrects a documented
second-job OOM caused by retained parent validation imports. Two consecutive100k
synthetic-row image jobs passed under512MiB/no-swap/0.1CPU: peak499,265,536 bytes,
zero cgroup OOM kills, attempts[1,1],302.06s including startup. Two consecutive
public synthetic jobs also passed first attempts with exact build/numerical
agreement. These probes cover the tested z-test workload, not every method.
Saved curated reports retain original immutable df559ad provenance. See
[curation](curation.md) and HANDOFF.md for seed, isolation and recovery evidence.
Existing free-plan guards/providers remain unchanged; no paid resources added.

# Authentication and sessions (T2.6)

Implemented under [ADR-0008](../decisions/ADR-0008-authentication.md). This is
backend-owned email/password authentication. The engine has no auth dependencies.

## Configuration and local use

Apply Alembic `0004` with migration-owner credentials, then run the API with the
restricted runtime login described in [database.md](database.md). No automatic
migration or user seeding occurs. Required settings for authenticated API routes:

- `DATABASE_URL`: PostgreSQL/psycopg runtime credentials.
- `SESSION_SECRET`: at least 32 characters, randomly generated locally; same value
  across replicas/restarts. Generate with
  `uv run python -c 'import secrets; print(secrets.token_urlsafe(48))'`.
- `CORS_ALLOWED_ORIGINS`: comma-separated exact browser origins including scheme
  and port, with no paths, credentials or wildcard. Include the frontend origin
  even if the API is served at the same origin: unsafe requests check Origin.
- `SESSION_COOKIE_SECURE=true` by default; local HTTP development must explicitly
  set it to `false`. Insecure cookies are rejected in `dev` and `demo` environments.

Copy [.env.example](../../.env.example), fill locally, and use
`uv run --env-file .env uvicorn experimentlab_api.main:create_app --factory --no-access-log`.
Health/version and documentation remain available without auth/DB configuration;
other `/api/v1` routes fail closed with 503 if auth configuration/database is missing.
Dotenv files are never loaded implicitly.

Serve browser and API under the same site in HTTPS (same origin or API subdomain),
using `credentials: "include"` on browser requests. SameSite=Lax cookies do not
support unrelated frontend/API sites. T2.20 must arrange same-site routing or
explicitly implement/test the ADR's bearer/refresh alternative before deployment.
TLS termination and trusted proxy addresses are deployment configuration. The
application uses ASGI's peer address, never directly trusts `X-Forwarded-For`.
Configure the ASGI server's proxy allowlist narrowly; arbitrary trusted forwarded
headers would defeat IP limits. No proxy or infrastructure was provisioned here.

## HTTP contract

All private/auth responses use `Cache-Control: no-store`. Errors use the existing
RFC 9457 format and omit submitted credentials, database errors and user existence.

| Endpoint | Contract |
|---|---|
| `GET /api/v1/auth/csrf` | Establish/reuse a 10-minute pre-auth session; JSON `csrf_token`, HttpOnly session cookie |
| `POST /api/v1/auth/register` | JSON `email`, `password`, optional `locale` (`en`/`pt-BR`); identical 202 `{"status":"accepted"}` for new/existing/deleted email; no automatic login |
| `POST /api/v1/auth/login` | JSON `email`, `password`; rotate session and return new `csrf_token`; invalid/deleted credentials give generic 401 |
| `GET /api/v1/auth/session` | Anonymous read-only status or own `id`, `email`, `locale`, absolute `expires_at` |
| `GET /api/v1/me` | Own profile/session; anonymous 401 |
| `POST /api/v1/auth/logout` | Revoke current session and expire browser cookie, 204 |
| `POST /api/v1/auth/logout-all` | Revoke all current user's sessions only, 204 |
| `GET /api/v1/auth/demo` | Anonymous read-only curated dataset metadata; no storage URI or personal profile |

Client flow: fetch CSRF, send `Origin` and `X-CSRF-Token` on registration/login,
then replace the in-memory CSRF token with the login response for later mutations.
All unsafe API methods (POST/PUT/PATCH/DELETE) require exact allowed Origin plus a
valid session-bound CSRF token. Registration/login accept pre-auth sessions. T2.8 explicitly allows the five
POST-only pure power calculations with pre-auth CSRF/Origin and existing limits;
all business mutations still require a signed-in user. There is no Origin/Referer fallback.
CSRF is an HMAC-SHA256 over the opaque cookie using a distinct namespace, compared
in constant time; it is returned in JSON and never in URLs. Changing sessions
invalidates the old CSRF token. Session cookies are never returned in JSON.

Emails are syntax-validated and lowercased; ownership of an address is not verified.
Registration passwords accept 12–128 Unicode characters without trimming or
composition rules; login accepts 1–128 to support existing credentials. Credential
JSON is capped at 8192 bytes before parsing, including streamed requests without
Content-Length. Extra credential fields and invalid locales are rejected.

## Credential/session persistence

`auth/service.py` is a narrow trusted SQL boundary for credentials, sessions and
limits; general user-facing CRUD remains actor-scoped. Passwords use argon2-cffi's
Argon2id defaults (64 MiB, time cost 3, parallelism 4), independent random salts and
successful-login rehash. Unknown-user login performs dummy verification; public
errors are generic, without a claim of perfectly equal network timing. Two
simultaneous password operations per service limit hashing memory; multiple API
processes multiply this bound and need deployment memory sizing.

A session cookie contains 32 random bytes encoded URL-safe (256 bits of entropy).
PostgreSQL stores only its SHA-256 digest. Secure cookies use
`__Host-experimentlab_session`, HttpOnly, Secure, SameSite=Lax, Path=/, no Domain.
The explicitly insecure local variant is named `experimentlab_session`.

Signed-in absolute lifetime defaults to 24 hours (`SESSION_LIFETIME_SECONDS`,
300–604800); idle timeout 30 minutes (`SESSION_IDLE_SECONDS`, 60–86400 and no greater
than lifetime). PostgreSQL time is authoritative. Requests advance idle expiry
up to the fixed absolute deadline; fetching CSRF does not extend that deadline.
Expired, revoked, malformed and soft-deleted-user sessions are rejected. Login
atomically replaces its previous session and limits a user to 10 sessions,
evicting least recently used others. Logout does not revoke other devices;
logout-all does. User deletion cascades sessions. Already executing requests may
finish during revocation; every subsequent request checks persisted session state.
Expired records are removed in bounded batches (100) during issuance; no scheduler
is required for correctness. Rotating SESSION_SECRET invalidates CSRF tokens and
starts a new rate-key namespace, so operational rotation should also revoke sessions.

## Persistent rate limiting

Counters are PostgreSQL atomic upserts committed independently of auth failures;
replicas/restarts with the same secret share them. Keys are namespaced HMACs of
peer/user/email, without plaintext IPs or emails. Fixed 60-second windows start on
first request; boundaries can admit a burst of two adjacent windows. Default limits:

| Scope | Limit | Environment setting |
|---|---:|---|
| Every guarded API request per peer | 120 | `AUTH_REQUEST_IP_LIMIT` |
| Every signed-in request per user | 300 | `AUTH_REQUEST_USER_LIMIT` |
| Registration/login combined per peer, before parsing/hashing | 10 | `AUTH_LOGIN_IP_LIMIT` |
| Login per normalized email, across peers | 5 | `AUTH_LOGIN_IDENTITY_LIMIT` |
| Registration per normalized email, across peers | 5 | `AUTH_LOGIN_IDENTITY_LIMIT` |
| CSRF fetch per peer | 30 | fixed |

Excess requests return 429 with conservative `Retry-After: 60`; failures also count.
Expired counter cleanup is bounded to 100 records older than one day per request.
Database failure gives 503, without bypassing limits/auth. Proxy/NAT peers share IP
budgets; tune settings at deployment. This is application-level abuse control,
not volumetric DDoS protection or a guaranteed process memory/connection quota.

## Authorization and demo policy

The global API guard derives `Actor` exclusively from a valid session, ignoring
caller-supplied owner IDs/headers. New private endpoints must use `require_user`;
public reads use `current_actor`, and pass that actor to `Repositories`/`JobQueue`.
System health/version/OpenAPI/Swagger routes are the explicit guard exemptions.
[T2.8 power POSTs](power-api.md) still pass the guard but can use pre-auth sessions
because they only compute prospective designs; other paths/methods gain no write
permission.
GET must remain free of business mutations. Direct SQL outside the auth boundary
is trusted internal code; the shared runtime role does not provide per-user RLS.

Anonymous demo defaults to public ownerless dataset metadata. An operator may set
`DEMO_WORKSPACE_OWNER_ID` to a **dedicated curated account**, never a personal user.
Only the demo endpoint uses that configured owner. `Actor(..., read_only=True)`
blocks repository creation, updates, deletes and queue enqueue even with a real
owner UUID; the actor is internal and never accepted from request input. T2.21
will seed curated demo records; no empty UI or real data was created in T2.6.
Future demo analysis, if offered, must not write this workspace or enqueue jobs.

OAuth, email verification and password-reset delivery are deferred as permitted
by ADR-0008. No admin reset endpoint or claim of verified email identity is made.
Account/object deletion and retention still need the lifecycle service noted in
storage.md before exposing those operations. This task introduces no upload or
statistical endpoints; those remain T2.7/T2.9.

## Security acceptance evidence

`apps/api/tests_db/test_auth.py` uses synthetic accounts, real PostgreSQL 16,
a separate disposable database and runtime grants. It verifies:

- Argon2id storage, password checks, policy rehash, invalid hashes, duplicate/deleted
  registration, generic failures and credential/input/log privacy.
- Cookie flags, digest-only persistence, login fixation/replay defense, restart
  persistence, absolute/idle expiry, soft deletion, logout/all, session cap/cascade.
- Missing/wrong/cross-session CSRF, untrusted Origin, CORS preflight, streamed body
  limits, unsafe configuration and fail-closed database/configuration errors.
- Concurrent rate increments, restart persistence, reset, identity limits across
  peers, forwarded-IP spoof rejection and HTTP Retry-After.
- Real session-to-repository tenant isolation, generic foreign/missing 404,
  anonymous and configured-owner demo access, denied read-only writes/enqueue.
- Populated 0003→0004 migration, downgrade/re-upgrade; existing migration suite
  checks metadata parity and full upgrade/downgrade.

Run `TEST_DATABASE_URL=<disposable local admin URL> make check`; exact results
are recorded in [HANDOFF.md](../../HANDOFF.md). No thresholds are relaxed.

Primary implementation references (checked 2026-12-04):
[Argon2-cffi hashing/rehashing](https://argon2-cffi.readthedocs.io/en/stable/howto.html),
[OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html),
[OWASP CSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

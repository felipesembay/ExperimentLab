# Actor-scoped repositories (T2.3)

Implemented on 2026-12-04 in `apps/api/src/experimentlab_api/repositories/`.
Prerequisite: T2.2 schema/migrations, unchanged by this task.

## Construction and transactions

```python
from experimentlab_api.repositories import Actor, Repositories

# Authentication supplies authenticated_user_id; never accept it from a request body.
# The service configures its engine with echo=False and hide_parameters=True.
with engine.begin() as connection:
    repositories = Repositories(connection, actor=Actor(authenticated_user_id))
    experiment = repositories.experiments.create({"name": "Checkout experiment"})
    repositories.audit.create(
        {
            "entity": "experiment",
            "entity_id": experiment["id"],
            "action": "created",
        }
    )
```

An actor is mandatory and frozen. `Actor(None)` explicitly requests anonymous
public metadata access. The actor comes from trusted authentication; the
constructor does not verify identities. There is no administrator/wildcard actor.
Session authentication and trusted actor dependencies are implemented in
[T2.6](authentication.md). `Actor(..., read_only=True)` also blocks all writes
and queue enqueue for a configured demo owner.

Repositories use a caller-owned synchronous SQLAlchemy connection and never
commit/roll back, allowing metadata, jobs and audit to share one transaction.
Services must roll back on failure before reusing the connection. PostgreSQL
constraints and triggers still apply. No new dependencies or migrations needed.

## Read/write contract

Each resource provides `get(id)` and `list_page(limit=50, offset=0, filters=None)`.
Pages are ordered by ID, bounded to 1–100 rows, with a closed set of FK filter
names. An inaccessible filter yields an empty page. Missing and inaccessible IDs
raise the same `ResourceNotFoundError` on lookups, supported mutations and inserts
with invalid parent references. The HTTP handler returns generic RFC 9457 404
details, omitting resource IDs and existence information.

Audit additionally accepts the logical filters `entity` and `entity_id`, because
its retained identifiers intentionally have no FK. These filters preserve scope.

| Repository | Scope | Supported mutations |
|---|---|---|
| `users` | Active actor's profile, excluding password hash | Locale update, lifecycle deletion |
| `datasets` | Own rows; ownerless public rows for reads | Create own upload/synthetic, rename/license update, delete own |
| `dataset_versions` | Visible dataset; owned dataset for writes | Append version |
| `column_mappings` | Visible version; owned version for writes | Append mapping |
| `experiments` | Active owner | Create, update name/status, lifecycle deletion |
| `plan_versions` | Owned experiment | Append version, update draft/lock fields (locked rows protected by DB) |
| `jobs` | Active owner | Create, update run-after, delete own; queue owns execution transitions |
| `runs` | Active creator, own experiment/plan/job, visible dataset/mapping | Create, update execution/result fields |
| `quality_reports` | Own run | Append report |
| `artifacts` | Own run | Append metadata |
| `decisions` | Active decision actor, own experiment/run | Append decision |
| `audit` | Active actor and still-owned entity in a closed registry | Append only |

Mutation mappings have explicit field allowlists. The actor assigns `owner_id`,
`created_by`, `decided_by` and `actor_id`; callers cannot override them. IDs,
creation times and relationship fields cannot be reassigned through updates.
Unknown fields, missing required create fields and unsupported operations raise
`ValueError`; transport schemas/services validate these inputs before use.

Every SELECT/UPDATE/DELETE carries a scope predicate. INSERT uses a single
`INSERT … SELECT … WHERE` checking the active actor and referenced parents,
including composite FKs. Authorization and insertion use the same SQL statement;
no unscoped preflight ID lookup is used. Parent chains are scoped recursively;
even pre-existing inconsistent cross-owner run references are hidden. All values
are bound parameters.

Public dataset metadata, versions and mappings are read-only. Anonymous callers
see only these records. A signed-in user can create a private run using public
inputs; its results remain private. Appending a mapping/version to the shared
catalog is rejected. Future mapping services can create owned dataset metadata
referencing an authorized public artifact. Public catalog seeding requires a
separate trusted ingestion path; these repositories cannot publish data globally.

Soft-deleted/nonexistent actors lose private reads/writes. Physical deletion of
owned roots follows T2.2 cascades; audit remains in the database, but entries for
deleted/unowned entities are hidden here. Audit entity names are singular:
`user`, `dataset`, `dataset_version`, `column_mapping`, `experiment`, `plan_version`,
`job`, `run`, `quality_report`, `artifact`, `decision`. Services must omit secrets,
account credentials, personal data and dataset rows from audit snapshots.

## Boundaries and verification

These are persistence primitives. Authentication/demo policy is implemented in [T2.6](authentication.md), worker
claiming/retries T2.4, run orchestration T2.9, and canonical hashes, audit generation
and decision rules T2.10. Services validate full JSON contracts and business
transitions; ownership checks do not establish statistical validity or justify
`ship`. Job payloads are opaque; workers must validate inputs and use the recorded
owner's actor for subsequent access.

The shared runtime role has no RLS: user-facing services must use these
repositories. Direct SQL/admin code is a separate trusted boundary. No production
CRUD endpoints were added before authentication. Test-only routes verify
GET/PATCH/DELETE foreign IDs produce the same 404 contract as missing UUIDs.

Run `make test-db` or `make check` with a disposable PostgreSQL 16 cluster (see
[database.md](database.md)). Tests use synthetic metadata for two accounts under
`SET LOCAL ROLE experimentlab_app`: all twelve resources, public/anonymous reads,
cross-user writes and parent references, pagination/filters, ownership-field
rejection, soft deletion, rollback and locked-plan protection. No real dataset
rows or cloud services are used.

Sources: [SQLAlchemy SELECT and subqueries](https://docs.sqlalchemy.org/en/20/core/selectable.html),
[SQLAlchemy transaction ownership](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html).

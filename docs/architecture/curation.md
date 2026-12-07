# Curated public demonstration (T2.21)

Acceptance established 2026-12-07, after deployed T2.20 and actual instance-handover
smoke passed. No new statistical methods, dependencies or relaxed tolerances.

- Verify Marketing A/B's approved CC0 manifest, bronze/silver checksums and row
  counts before any publication. Publish full source and a reproducible100k-row
  sample with explicit provenance; never infer its undocumented intended allocation.
- Cookie Cats/ab_data have unconfirmed redistribution permissions: do not publish
  their rows. Real-data README results remain exploratory with limitations.
- Register immutable ownerless public datasets/mappings through an operator-only
  seed command. Repeated seeding must preserve IDs/checksums and not duplicate jobs.
- Use a dedicated non-login curated identity and existing worker/engine for saved,
  clearly synthetic examples. Anonymous readers get only bounded curated results,
  no personal profile, private artifacts or write access. Existing private routes
  and closed registration/uploads remain protected.
- Display saved examples on the existing Overview using existing report components
  in EN/pt-BR. No placeholder pages or anonymous computation on the shared workspace.
- Verify source/license refusal, idempotency, public/private isolation and genuine
  report publication with PostgreSQL; run appropriate full gates and public smoke.
- Record actual dataset/sample results and immutable build/source/lock provenance.
  Source rows/secrets remain outside Git; keep the existing US$0 hosting guards.

## Operation

Run `python -m experimentlab_api.curation --root <verified-input-root> --state <private-output.json>`
explicitly as an operator, inside the **same frozen image and commit** as the live
API/worker. The root contains configs/datasets and data/bronze + data/silver; mount
those directories read-only. Supply restricted application DATABASE_URL and an
operator S3 credential with both read/write scopes. Migration-owner credentials,
frontend proxy secrets and session secrets are not needed. No seed runs at startup.
Set DEMO_WORKSPACE_OWNER_ID to the dedicated identity emitted in the state file.

Stable UUIDs, short operator advisory locks and immutable-record comparisons make
repeat registration fail closed on mismatched existing content. A repeat at the
same build reuses pending/succeeded example runs; a failed example requires
operator review, never a hidden retry or fabricated result. Seed auditing is
append-only. Real artifacts are ownerless/source=public; the synthetic reference
remains owned by the dedicated workspace/source=synthetic, preserving SQL labeling
constraints. Its intentionally invalid password-hash marker prevents any login;
no shared demo password or personal identity is exposed.

The approved catalog contains the full588,101-row CC0 Marketing source, its
100,000-row sample (PCG64 seed20261207, without replacement), and a400-row fixed
synthetic educational reference. Only the synthetic reference has saved worker
quality/frequentist examples, explicitly exploratory. The source's undocumented
allocation is not manufactured to create an SRM result; real exploratory summaries
in README/report use QualityConfig with no expected allocation. Cookie Cats and
ab_data rows remain unpublished.

GET/auth/demo returns at most3 completed examples from the fixed designated
non-login account, with normal RunView contracts. It never grants access to the
private /runs or /experiments endpoints, accepts no client owner override, and
performs no computation/job enqueue. EN/pt-BR Overview uses existing RunReport
components; the catalog explains sampling, post-treatment exposures and limitations.

## Consecutive-job memory finding

The initial live seed succeeded but the second job needed recovery. Render event
`evt-dcbcu18jo6nc73dj96ig` recorded an OOM at512MiB on2026-12-07. Deferred handler
imports alone did not bound later jobs: fenced result publication intentionally
loads numerical validation into the parent, retaining libraries before the next
calculation. The public supervisor therefore runs the existing worker with
`--max-jobs 1`: idle polling stays warm; after a complete claimed job it exits
cleanly and is replaced, while the API remains running. Unexpected nonzero exits
still fail the container. Native workers retain their default long-lived mode.
No numerical checks, hard deadlines, lease fencing or retry limits are disabled.

The explicit resource probe now requires two consecutive100k-row jobs, each on
its first attempt, and zero cgroup OOM kills under512MiB/no-swap/0.1CPU. Final
measurement and public verification are recorded in HANDOFF.md. The original
failure/recovery remains documented rather than erased.

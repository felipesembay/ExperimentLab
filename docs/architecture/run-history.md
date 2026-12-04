# Run history, comparison, replay and export (T2.11)

## Acceptance criteria

- Authenticated owner-scoped history, newest first with stable ID tie-breaker,
  bounded pagination and optional experiment/status/type filters. No dataset rows.
- Side-by-side comparison of 2…10 distinct authorized runs, explicit input
  differences and exact statistical-output equality only for matching completed
  inputs. No pooled estimate, automatic method choice or new hypothesis test.
- Re-execution creates a new durable job/run and audited source link, preserving
  validated snapshots, methods/defaults, seed, classification and build exactly.
  Changed build/input snapshot returns 409 rather than silently substituting data.
  Original run must have succeeded. Existing capacity/archive/CSRF rules apply.
- JSON preserves the full stored result contract plus frozen input/build snapshots;
  CSV summarizes each comparison; Markdown includes quality, limitations,
  interpretations and reproducibility. All retain synthetic labels and distinguish
  raw/adjusted p-values, confirmatory/exploratory and pointwise intervals.
- Spreadsheet cells derived from text neutralize formula/control prefixes;
  Markdown escapes untrusted text. Filenames use only validated run UUIDs.
- Exact deterministic and same-seed stochastic replay are tested through a real
  worker, excluding new run IDs and computed timestamps from output equality.
  Numerical acceptance tolerances remain unchanged.

## API

- GET `/api/v1/runs`: limit 1…100, offset >= 0, optional experiment_id/status/run_type.
- GET `/api/v1/runs/compare?ids=<uuid>&ids=<uuid>`: run views in caller order,
  input difference keys and equality metadata. Failed/incomplete runs can be
  inspected; output equality is null until matching runs all succeed.
- POST `/api/v1/runs/{id}/rerun`: no input overrides; returns202/new RunView.
- GET `/api/v1/runs/{id}/export?format=json|csv|md`: completed results as an
  attachment. No business recommendation is inferred by export/compare.

Single-run MVP exports are bounded to 1 MiB; larger exports return413 and require
an async artifact workflow before extending this boundary. No large export work
runs in an HTTP thread. Source datasets are never exported. JSON is canonical
UTF-8; CSV uses UTF-8 BOM and RFC-style quoting. Text cells with leading formula
characters or controls are prefixed with an apostrophe; numeric cells retain
numeric signs. Markdown reports missing/unbounded limits as such, not zero.

A replay audits its source ID without adding that ID to the input fingerprint.
The fingerprint covers frozen request, plan/lock, mapping/data identity,
classification, analyses and build. Any changed component rejects exact replay.
Old plan versions remain usable as historical inputs; a superseded plan cannot
receive a new ship recommendation under T2.10. Re-running is not a new independent
experiment and does not remove peeking or multiplicity concerns.

## Verification and boundaries

Synthetic integration tests execute real PostgreSQL jobs in isolated worker
processes for proportion z, seeded bootstrap and seeded permutation. Replay
compares complete statistical payloads after removing only run IDs and the
per-result computed timestamp, including the nested provenance run ID. Changing
a numerical result by even 1e-14 or changing quality is not silently rounded away.
The comparison endpoint does not loosen the validation protocol's tolerances.

No new schema revision or dependency is needed. Replay uses the existing
analysis.run registry and applies the same eight-pending-job owner limit,
300-second worker timeout and three-attempt policy. Source/replay audit and queue
records commit atomically. History pagination is by creation timestamp then UUID;
concurrent new inserts can shift offsets, so it is not a frozen pagination snapshot.
Only successful completed results export/replay; queued/failed runs remain visible
in history and side-by-side views. Run comparisons are limited to 10 complete
views; history returns metadata without datasets or result bodies.

JSON includes the frozen plan/mapping/request/build snapshots, not storage
credentials, paths, raw data or a fresh analysis. Export does not persist a
separate artifact or alter a run/decision. Oversized single-run exports are
explicitly rejected at 1 MiB; bulk or larger async export remains an extension.
Engine formulas, statistical references, interpretation templates and numerical
tolerances are unchanged by this task.

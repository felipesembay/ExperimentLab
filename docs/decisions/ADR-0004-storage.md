# ADR-0004 — PostgreSQL for metadata, Parquet for data, no DVC in MVP

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Need: transactional metadata (plans, runs, audit), analytical datasets up to ~14M rows, dataset versioning, low/no cost hosting (Neon free tier has small storage, ~0.5 GB at last check — verify).

## Options
- Everything in Postgres (datasets as tables): simple, but blows free storage and is slow for analytics.
- **Postgres metadata + Parquet (zstd) files**, read with DuckDB/Polars/pandas: compact, fast, cheap object storage.
- DVC for dataset versioning: good for ML repos, but requires a remote and adds a second versioning system next to the DB.

## Decision
Postgres stores metadata, results (JSONB) and audit. Datasets stored as content-addressed Parquet (`sha256`), registered in `dataset_versions`. Public raw files are not stored in git; manifests in `configs/datasets/` contain URL, license, checksum. DVC deferred; re-evaluate in Phase 6 if pipeline artefact lineage needs it. Delta Lake only inside Databricks.

## Consequences
+ Cheap, fast, reproducible via checksum. − Must implement minimal lineage (dataset_version.provenance JSON: parent version, transform, code SHA).

## Implementation (T2.5, 2026-12-04)

Backend-neutral Parquet references, atomic local publication, conditional S3 writes
and verified read snapshots are implemented in the API storage adapters. The S3
SDK is optional; no cloud resource is provisioned. [Contract, configuration and tests](../architecture/storage.md).

# Synthetic data for platform testing

Generate the three user-requested test dataframes from the repository root:

```sh
uv run python scripts/generate_synthetic_data.py
```

Outputs are in `data/synthetic/platform-tests/` (Git-ignored). Each dataset has CSV
and zstd Parquet versions. `synthetic_platform_tests.zip` contains all six files,
a checksum/mapping manifest, a README and `load_dataframes.py`. Run or import the
loader to obtain `df_binary`, `df_continuous` and `df_quality` as pandas dataframes.
The seed defaults to20261207; the manifest records library versions and SHA-256
checksums. All rows and metadata are explicitly classified **synthetic**; there
are no real users or experimental observations. Generator/source license: MIT.

| Dataset | Rows | Intended test |
|---|---:|---|
| `synthetic_binary_ab` | 5,000 | Balanced binary conversions; generating probabilities0.10/0.13 |
| `synthetic_continuous_revenue` | 4,000 | Balanced nonnegative revenue; Gamma(shape2, scale15), treatment multiplier1.08, rounded to cents |
| `synthetic_quality_issues` | 1,010 | Deliberate SRM, duplicates, multiple assignment, missing IDs/outcomes, unknown arm and invalid binary outcome |

Upload CSV or Parquet into a local authenticated platform workspace, explicitly
select **synthetic**, and map `user_id` as the unit ID and `treatment` as the arm.
Declare labels `control` and `treatment` and an intended allocation of50/50. Map
`converted` as binary, or `revenue` as continuous. Keep the quality-case unknown
label `unmapped` unmapped and retain its defects to exercise quality checks.
The public read-only demonstration intentionally keeps registration/uploads closed.

These parameters describe the data-generating process, not measured effects or
promises of significance. Declare a plan before analysis; use the existing binary
or continuous methods explicitly. The quality-case results are invalid by design
and should not support a release decision. CSV encodes nulls as empty cells;
Parquet preserves column types/nulls.

Verification: `uv run pytest apps/api/tests/test_synthetic_testing_data.py -q`
checks reproducibility, six upload-parser round trips, loader/archive contents,
clean-data integrity and the intended DQ-01/02/04/05/07/09 failures.

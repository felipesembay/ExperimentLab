# Data Catalog

Status: updated 2026-12-03 (T1.13) — Marketing A/B and Cookie Cats **ingested** (bronze + silver, checksums recorded in `configs/datasets/*.ingested.json`); others not yet downloaded. Fields marked *pending ingestion* (checksum, obtained date, verified row count, license confirmation) are filled by the ingestion task (T1.12/T1.13 and later phases). Machine-readable manifests: [`configs/datasets/`](../../configs/datasets/).

Legend for evidence column: **Verified** = checked against a primary source during Phase 0 · **Reported** = stated by secondary sources/community analyses, to verify at ingestion · **Unknown**.

## Summary

| # | Dataset | Phase | Classification | Rows (status) | Treatment | Primary outcome | Randomization unit | License (status) |
|---|---|---|---|---|---|---|---|---|
| 1 | Marketing A/B Testing | 1 | Experimental (claimed) | 588,101 (Verified at ingestion) | `test_group`: ad vs psa | `converted` | user (assumed) | CC0-1.0 (Verified via Kaggle API metadata, 2026-12-03) |
| 2 | Cookie Cats | 1 | Experimental (claimed) | 90,189 (Verified at ingestion) | `version`: gate_30 vs gate_40 | `retention_1`, `retention_7` | player (install) | **Unknown** (Kaggle metadata, 2026-12-03) → local use only, no redistribution |
| 3 | Landing page `ab_data.csv` | 2/3 | Experimental with known assignment defects | 294,478 (Reported, consistent across sources) | `group` / `landing_page` | `converted` | user | Unclear (Udacity course material re-uploaded) — to verify |
| 4 | Fast Food Marketing Campaign | 3 | Experimental (claimed), clustered & repeated | ≈548 = 137 stores × 4 weeks (Reported) | `Promotion` (1/2/3) | `SalesInThousands` | store (LocationID) — markets possibly involved | Kaggle metadata: "Other (specified in description)" — description to read |
| 5 | Hillstrom MineThatData E-mail | 5 | Experimental (randomized 1/3 each arm, per original challenge) | 64,000 (Reported) | `segment`: Mens / Womens / No E-Mail | `visit`, `conversion`, `spend` | customer | Original blog terms — to verify |
| 6 | Criteo Uplift v2.1 | 5/6 | Experimental (incrementality test), anonymized, sub-sampled | 13,979,592 (Verified via TFDS catalog listing) | `treatment` (≈85 % treated) | `visit`, `conversion` | user (anonymized) | CC BY-NC-SA 4.0 text on official page — confirm applicability |

## 1. Marketing A/B Testing
- **Source**: https://www.kaggle.com/datasets/faviovaz/marketing-ab-testing (Kaggle; requires Kaggle account/API token).
- **Columns (Verified, raw → silver)**: `Unnamed: 0` (index artefact, dropped), `user id`→`user_id`, `test group`→`test_group` (`ad` / `psa`), `converted` (bool→int8), `total ads`→`total_ads`, `most ads day`→`most_ads_day`, `most ads hour`→`most_ads_hour`.
- **Ingestion (2026-12-03)**: raw sha256 `de6ce8de…7e17f2`, 588,101 rows, 588,101 distinct users, observed split ad 96.0 % / psa 4.0 %. Quality report: `insufficient_information` (SRM not assessable).
- **Unit**: user. **Treatment**: ad. **Control**: PSA (public service announcement).
- **Allocation**: highly unbalanced (≈96 % ad / 4 % psa, Reported). The *intended* allocation is not documented → SRM test is `insufficient_information` unless the user declares an expected ratio. This is a deliberate teaching case (BR-04).
- **Covariates**: `total ads`, `most ads day`, `most ads hour` are **post-treatment exposure measures** (they describe ads seen during the campaign) → must NOT be used for adjustment or balance as pre-treatment covariates.
- **Limitations**: no timestamps of assignment, no revenue → business impact requires explicit user-supplied assumptions; provenance of the original campaign unknown.

## 2. Cookie Cats
- **Source**: https://www.kaggle.com/datasets/yufengsui/mobile-games-ab-testing (originally a DataCamp project dataset, Reported).
- **Columns (Verified)**: `userid`, `version` (gate_30 / gate_40), `sum_gamerounds`, `retention_1`, `retention_7`.
- **Ingestion (2026-12-03)**: raw sha256 `9f530270…263dc8`, 90,189 rows/players (gate_30 44,700; gate_40 45,489). `sum_gamerounds`: median 16, max 49,854 (in gate_30; gate_40 max 2,640). Quality report: `insufficient_information`. Under an *assumed* 50/50 design the SRM χ² p = 0.0086 (above the 0.001 critical threshold).
- **Unit**: player, assigned at install. **Treatment**: gate moved from level 30 to 40.
- **Outcomes**: 1-day and 7-day retention (binary); `sum_gamerounds` (heavy-tailed count, extreme maximum reported).
- **Limitations**: no install date/timestamps, no pre-experiment covariates → CUPED impossible on real data (use synthetic simulator); `sum_gamerounds` window definition must be confirmed from source description; group sizes slightly unequal — expected allocation should be declared (50/50 plausible but undocumented).

## 3. Landing page experiment (`ab_data.csv`)
- **Source**: originally Udacity Data Analyst Nanodegree project "Analyze A/B Test Results"; multiple Kaggle/GitHub re-uploads. A trustworthy canonical copy and its license still need confirmation (T3.x). Do not ingest until license is clarified; if unclear, use only for local teaching and do not redistribute.
- **Columns (Reported)**: `user_id`, `timestamp`, `group` (control/treatment), `landing_page` (old_page/new_page), `converted`.
- **Known issues (Reported by community analyses)**: rows where `group` and `landing_page` disagree; at least one duplicated `user_id`. These are **features** for the Data Quality module (invalid assignment, multi-assignment), not things to silently fix.
- Has timestamps (≈3 weeks, Reported) → enables time-based checks and sequential demos.

## 4. Fast Food Marketing Campaign
- **Source**: https://www.kaggle.com/datasets/chebotinaa/fast-food-marketing-campaign-ab-test
- **Columns (Reported)**: `MarketID`, `MarketSize`, `LocationID`, `AgeOfStore`, `Promotion`, `week`, `SalesInThousands`.
- **Design**: 3 promotions; each store observed for 4 weeks → **repeated measures, clustered by store**, stores nested in markets. Analyses that treat 548 rows as independent overstate precision (SR-03).
- **Pre-treatment covariates**: `MarketSize`, `AgeOfStore` (plausibly pre-treatment). No pre-period sales.
- **Limitations**: randomization procedure only loosely described; small number of clusters (137 stores, ~10 markets) → cluster-robust SEs with few clusters need small-sample corrections (CR2 / wild cluster bootstrap).

## 5. Hillstrom MineThatData E-mail Analytics Challenge (2008)
- **Primary source**: Kevin Hillstrom's MineThatData blog post (March 2008); CSV historically at `http://www.minethatdata.com/Kevin_Hillstrom_MineThatData_E-MailAnalytics_DataMiningChallenge_2008.03.20.csv` (Reported by causeinfer and libuplift docs; liveness not yet verified). Loaders in scikit-uplift (`fetch_hillstrom`) and TFDS mirror it.
- **Columns (Reported)**: `recency`, `history_segment`, `history`, `mens`, `womens`, `zip_code`, `newbie`, `channel`, `segment`, `visit`, `conversion`, `spend`.
- **Design**: customers who purchased in the last 12 months, randomized ≈1/3 each to Mens e-mail, Womens e-mail, no e-mail; outcomes over the following two weeks.
- **Pre-treatment covariates**: all customer-history fields.
- **Limitations**: 2008 retail context; `spend` is zero-inflated; license/redistribution terms unclear → do not redistribute the file; download from source.

## 6. Criteo Uplift Prediction Dataset (v2.1)
- **Sources**: https://ailab.criteo.com/criteo-uplift-prediction-dataset/ (official) · https://huggingface.co/datasets/criteo/criteo-uplift · paper: Diemert et al., "A Large Scale Benchmark for Individual Treatment Effect Prediction and Uplift Modeling", arXiv:2111.10106.
- **Columns**: `f0`–`f11` (anonymized, randomly projected features), `treatment`, `exposure`, `visit`, `conversion`.
- **Rows**: 13,979,592 (TFDS listing; to confirm against checksum at download).
- **Design**: incrementality test; treatment ratio ≈85 %.
- **Critical caveats**:
  - `exposure` is **post-treatment** (only treated users can be exposed) → never a covariate; only usable for ITT vs exposure-based analyses with explicit assumptions.
  - Features are anonymized/projected; no business interpretation of segments.
  - Data was sub-sampled and processed by Criteo; results **do not recover the incremental effect of Criteo's original campaigns**.
  - License: official page shows CC BY-NC-SA 4.0 text; a 2026 paper describes "research-use terms". Confirm before use; non-commercial use only in any case.
- **Size planning**: compressed CSV ≈ hundreds of MB; Parquet zstd expected ≈ 0.3–0.6 GB (estimate, to measure).

## Catalog field template (per manifest)
`id, name, source_urls, license, license_verified (bool), version, obtained_at, sha256, row_count, columns{name: {dtype, description, role, pre_treatment}}, treatment{column, control_value, arms}, outcomes[], experimental_unit, randomization_unit, covariates[], known_limitations[], randomization_evidence, classification`.

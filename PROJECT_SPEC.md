# ExperimentLab — Project Specification

Version: 0.1 (Phase 0 draft, pending owner approval) · Last update: 2026-12-03

ExperimentLab is an end-to-end platform for designing, validating, analysing and reporting controlled experiments, extended with causal inference and uplift modelling. Statistical correctness takes precedence over feature count.

Related documents: [ROADMAP](ROADMAP.md) · [TASKS](TASKS.md) · [Architecture](docs/architecture/overview.md) · [Statistical specs](docs/statistics/README.md) · [Data catalog](docs/datasets/catalog.md) · [ADRs](docs/decisions/) · [Phase 0 analysis](docs/planning/phase0-analysis.md)

---

## 1. Scope

### 1.1 In scope (full product, phased)
Experiment design and pre-registration; power analysis; data ingestion and catalog; data quality and experiment validation; frequentist, Bayesian and sequential analysis; variance reduction; causal inference; uplift modelling; simulation lab; business impact; experiment tracking; reports; AI analyst; assignment SDK and event ingestion. Phase allocation: see [ROADMAP](ROADMAP.md).

### 1.2 MVP scope (Phases 1–2)
| Area | Included in MVP | Excluded from MVP |
|---|---|---|
| Design | Experiment form, hypotheses, metrics (primary/secondary/guardrail), α, power, MDE, allocation, pre-registration lock, plan versioning + audit | Approval workflows, templates library |
| Power | 2 proportions, 2 means, unequal allocation, multi-arm (pairwise vs control with Bonferroni/Holm-safe α), cluster design effect, duration; curves | Repeated measures, simulation-based power for arbitrary designs (Phase 3) |
| Data | CSV + Parquet upload, curated public datasets (Marketing A/B, Cookie Cats; ab_data as quality case), column mapping | Excel, JSON, PostgreSQL connector, external APIs |
| Quality | Missing, duplicates, multi-assignment, invalid arms, impossible values, SRM (declared allocation), SMD balance, outlier flags, severity + overall status | Instrumentation checks needing event logs, differential attrition (needs timestamps/exposure; Phase 3) |
| Frequentist | z-test, χ², Fisher, logistic regression (statsmodels), RD/RR/OR, Welch/Student t, Mann–Whitney, bootstrap CI, permutation test, Cohen's h/d, Holm/BH/Bonferroni | ANOVA family, TOST, cluster-robust, delta method for ratio metrics (Phase 3) |
| Simulation | Type I error, power, coverage, peeking inflation; seeded | Confounding, HTE, clusters, seasonality (Phase 3) |
| Tracking | Runs with seed, versions, params, results JSON, status, decision, audit log; history & compare | MLflow (Phase 5) |
| Export | JSON, CSV, Markdown | HTML, PDF (Phase 7) |
| UI | Overview, Experiment Designer, Power Analysis, Data Catalog, Dataset Explorer, Data Quality, Frequentist Analysis, Simulation Lab (basic), Experiment History, Documentation, Settings; dark/light; EN + pt-BR scaffold | Pages for unbuilt modules (no empty pages) |
| Auth | Email/password or OAuth (ADR-0008 accepted; email/password implemented in T2.6), per-user isolation, demo read-only mode | Teams/RBAC |

### 1.3 Out of scope (whole project unless re-approved)
Kubernetes, Kafka, Airflow, multi-region deployment, real-money billing, collection of personal data beyond account email, commercial use of non-commercial datasets (Criteo is CC BY-NC-SA per source page — to confirm).

## 2. Functional requirements (MVP)

Identifiers are referenced by tasks and tests.

### FR-DES — Experiment design
- FR-DES-01 Create/edit an experiment with all fields listed in §6.1 (data contract `ExperimentPlan`).
- FR-DES-02 A plan can be **locked** (pre-registered). Locking stores an immutable version with a SHA-256 content hash and timestamp.
- FR-DES-03 Edits after lock create a new plan version with mandatory change reason; all versions remain readable; diff between versions is viewable.
- FR-DES-04 Every analysis run references the plan version it was executed against. Analyses whose method/metric differ from the locked plan are labelled `exploratory`.

### FR-PWR — Power analysis
- FR-PWR-01 Solve for any one of {n per arm, MDE, power} given the others, for two proportions and two means (pooled-variance-free formulas; see docs/statistics/power-analysis.md).
- FR-PWR-02 Support allocation ratio k = n_T / n_C ≠ 1.
- FR-PWR-03 Multi-arm: m treatments vs control, per-comparison α adjusted by declared strategy.
- FR-PWR-04 Cluster designs: design effect DEFF = 1 + (m̄ − 1)·ICC (equal cluster size; CV-adjusted formula as option).
- FR-PWR-05 Duration = ceil(total required units / (daily eligible traffic × fraction in experiment)).
- FR-PWR-06 Curves: n vs MDE, power vs n, power vs effect size, duration vs traffic.
- FR-PWR-07 UI states that this is **prospective** power; post-hoc "observed power" is never computed.

### FR-DAT — Data
- FR-DAT-01 Upload CSV/Parquet up to configured limits; validate type/size/encoding; store as Parquet with checksum.
- FR-DAT-02 Register curated public datasets from catalog manifests (`configs/datasets/*.yaml`), including checksum verification.
- FR-DAT-03 Column mapping: user_id, treatment (required); outcome(s) (required); timestamp, revenue, session_id, cluster_id, covariates, pre-experiment metrics (optional). Missing optional roles disable dependent checks with explicit `insufficient_information`.
- FR-DAT-04 Users only see their own uploads plus public datasets.

### FR-DQ — Data quality
- FR-DQ-01 Run the check suite in docs/statistics/data-quality.md; each check returns `{id, status, severity, evidence, message}`.
- FR-DQ-02 Severity: `info | warning | critical`. Overall status: any critical → `invalid`; else any warning → `warning`; else if a required check could not run → `insufficient_information`; else `valid`.
- FR-DQ-03 `invalid` blocks confirmatory conclusions: analyses still run but results are tagged `not_confirmatory` and the decision field cannot be set to `ship`.
- FR-DQ-04 Valid SRM/balance is phrased as "no detectable imbalance", never as proof of correct randomization.

### FR-FREQ — Frequentist analysis
- FR-FREQ-01 Methods listed in §1.2, each returning `AnalysisResult` (§6.4).
- FR-FREQ-02 Method choice is explicit (from plan or user); no automatic switching on normality tests.
- FR-FREQ-03 Interpretations produced by deterministic templates obeying docs/statistics/interpretation-rules.md.
- FR-FREQ-04 Practical significance: compare CI with declared MDE/ROPE-like threshold and report one of {`significant_and_practical`, `significant_practical_uncertain`, `significant_not_practical`, `inconclusive`, `no_practical_effect_supported` (only when CI lies within ±threshold)}.

### FR-SIM — Simulation
- FR-SIM-01 Generate synthetic experiments with configurable n, baseline, effect, variance, allocation, distribution, seed.
- FR-SIM-02 Monte Carlo runs (bounded: ≤ 20k replications in UI, more offline) estimating type I error, power, coverage, bias, RMSE, and peeking inflation.
- FR-SIM-03 Synthetic data is always labelled `synthetic` in storage, UI and exports.

### FR-TRK — Tracking
- FR-TRK-01 Each run stores: run_id, experiment_id, plan_version_id, dataset_version_id, method, params, seed, engine version, git SHA, dependency lock hash, started/finished, duration, status, warnings, result JSON, user.
- FR-TRK-02 Re-run a past run with identical inputs; results must match within tolerance defined per method (exact for deterministic methods; same seed → identical for stochastic).
- FR-TRK-03 Append-only audit log for plan, decision and dataset changes.

### FR-EXP — Export
- FR-EXP-01 Export run results as JSON (full contract), CSV (tabular summary), Markdown (technical summary with reproducibility block).

## 3. Non-functional requirements
| ID | Requirement | Target (MVP) |
|---|---|---|
| NFR-01 Correctness | Engine validated against SciPy/statsmodels and Monte Carlo per validation protocol | 100 % of MVP methods have reference + MC tests |
| NFR-02 Test coverage | Line coverage of `experimentlab.stats`, `.power`, `.quality` | ≥ 95 %; API ≥ 80 % |
| NFR-03 Reproducibility | Same inputs + seed + lockfile → identical outputs | Enforced by regression tests |
| NFR-04 Latency | Power calculations and analyses on ≤ 1M rows | p95 < 500 ms (sync power), analysis job < 10 s on demo host |
| NFR-05 Security | OWASP ASVS L1 basics: authN, per-user isolation, input validation, no secrets in repo, CORS allowlist, rate limiting | Security tests in CI |
| NFR-06 Privacy | No raw personal data in logs or LLM prompts; data deletion endpoint; retention policy | Documented + tested |
| NFR-07 Accessibility | WCAG 2.1 AA for core flows (contrast, keyboard, chart text alternatives) | axe checks in E2E |
| NFR-08 i18n | All UI strings externalized; EN complete, pt-BR ≥ core flows | Lint for hard-coded strings |
| NFR-09 Cost | Recurring cost of the public demo | US$ 0/month baseline; any paid service needs owner approval |
| NFR-10 Observability | Structured JSON logs with request/run IDs; health endpoint | MVP; OTel in Phase 9 |
| NFR-11 Portability | Runs locally with `docker compose up`, no cloud account required | MVP |

## 4. Constraints
- Python 3.12, managed by `uv`; Node 22 LTS + pnpm.
- Heavy processing never in frontend serverless functions.
- No paid services, remote pushes or deploys without owner authorization.
- Raw datasets never committed to git.
- Synthetic data never presented as real results.
- No invented references, metrics or benchmarks: everything cited must be verified (docs/references.md tracks verification).

## 5. Business rules
- BR-01 Decision recommendation (`ship | do_not_ship | iterate | inconclusive | invalid_experiment`) is derived by a documented rule using: data-quality status, primary-metric result vs MDE, guardrail results, and (from Phase 7) financial impact. LLMs never decide.
- BR-02 `ship` is impossible when quality status is `invalid`, any guardrail shows significant harm beyond its tolerance, or analysis is `exploratory`.
- BR-03 Non-significant results are reported as `inconclusive` unless the CI excludes effects ≥ MDE (then "effect smaller than MDE supported").
- BR-04 Expected allocation must be declared for SRM; otherwise SRM = `insufficient_information`.
- BR-05 Covariates used for adjustment (Phase 3+) must be flagged `pre_treatment = true`; post-treatment variables are rejected.
- BR-06 Plan changes after lock require a reason and are audit-logged.

## 6. Data contracts (summary; JSON Schemas generated from Pydantic models in Phase 1–2)

### 6.1 ExperimentPlan
`name, description, business_objective, hypothesis_null, hypothesis_alternative, arms[{key, name, is_control, allocation}], randomization_unit, analysis_unit, target_population, inclusion_criteria, exclusion_criteria, primary_metric (MetricSpec), secondary_metrics[MetricSpec], guardrail_metrics[MetricSpec + tolerance], baseline, mde{type: absolute|relative, value}, alpha, power, sidedness, start_date, planned_duration_days, stopping_rules, analysis_method, multiple_comparison_strategy`.

### 6.2 MetricSpec
`key, name, type: binary|continuous|count|ratio, direction: increase|decrease, column (or numerator/denominator for ratio), unit, aggregation, is_guardrail, tolerance`.

### 6.3 DatasetVersion & ColumnMapping
DatasetVersion: `id, dataset_id, source: upload|public|synthetic, classification: experimental|observational|synthetic, storage_uri, format=parquet, sha256, row_count, schema{column: dtype}, created_at, license`.
ColumnMapping: `user_id, treatment, outcomes[], timestamp?, revenue?, session_id?, cluster_id?, covariates[], pre_experiment_metrics[], treatment_labels{raw_value: arm_key}`.

### 6.4 AnalysisResult (schema_version "1.0")
```json
{
  "schema_version": "1.0",
  "method": {"id": "two_proportion_ztest", "name": "...", "version": "1.0"},
  "estimand": "difference in conversion proportions (T − C)",
  "hypotheses": {"null": "...", "alternative": "...", "sidedness": "two-sided"},
  "assumptions": [{"id": "independence", "description": "...", "checked": false, "status": "assumed"}],
  "arms": [{"key": "control", "n": 0, "summary": {"mean": 0.0, "sd": null, "successes": 0}}],
  "statistic": {"name": "z", "value": 0.0},
  "p_value": 0.0,
  "confidence_interval": {"level": 0.95, "lower": 0.0, "upper": 0.0, "method": "wald_unpooled"},
  "effect_size": {"name": "cohens_h", "value": 0.0},
  "lift": {"absolute": {"estimate": 0.0, "ci": [0.0, 0.0]}, "relative": {"estimate": 0.0, "ci": [0.0, 0.0], "method": "log_ratio_delta"}},
  "practical_significance": "inconclusive",
  "diagnostics": [],
  "warnings": [],
  "limitations": [],
  "interpretation": {"statistical": "...", "business": "..."},
  "provenance": {"engine_version": "0.1.0", "seed": null, "computed_at": "..."}
}
```

### 6.5 QualityReport
`overall_status: valid|warning|invalid|insufficient_information, checks[{id, name, status: pass|fail|skipped, severity: info|warning|critical, evidence{...}, message, reference}]`.

## 7. Acceptance criteria (MVP, end of Phase 2)
1. A user can, without code: create and lock a plan; compute sample size and duration; select Marketing A/B or Cookie Cats or upload a CSV; map columns; see a quality report; run a frequentist analysis; read CI, effect size, lifts and templated interpretation; export JSON/CSV/Markdown; find the run in history and re-run it with identical output.
2. All MVP statistical methods pass reference tests (vs SciPy/statsmodels) and Monte Carlo acceptance criteria from docs/statistics/validation-protocol.md.
3. An experiment with a critical quality issue (e.g. ab_data multi-assignment beyond threshold, or a synthetic SRM case) is flagged `invalid` and cannot be marked `ship`.
4. `docker compose up` brings up db, api, worker, web locally; CI runs lint, type check, unit, validation (fast subset), API and E2E smoke tests.
5. Public demo deployed (after owner approval of hosting) at US$ 0/month with curated datasets.
6. README, PROJECT_STATE, HANDOFF, statistical method docs updated.

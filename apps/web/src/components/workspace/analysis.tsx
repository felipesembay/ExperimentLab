"use client";
import { useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiWrite, type Schemas } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { METHODS } from "@/lib/plan";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { StatusBadge } from "@/components/feedback/status-badge";
import { QualityDashboard } from "@/components/charts/quality-dashboard";
import { IntervalPlot } from "@/components/charts/interval-plot";
import { RateByVariant } from "@/components/charts/rate-by-variant";
import { Choice, Field, PageHeading, Pagination, Panel } from "./fields";

export function AnalysisPage({ mode }: { mode: "quality" | "frequentist" }) {
  const t = useTranslations("Analysis");
  const w = useTranslations("Workspace");
  const session = useSession();
  const search = useSearchParams();
  const [experiment, setExperiment] = useState("");
  const [experimentOffset, setExperimentOffset] = useState(0);
  const [dataset, setDataset] = useState("");
  const [datasetOffset, setDatasetOffset] = useState(0);
  const [version, setVersion] = useState("");
  const [planId, setPlanId] = useState("");
  const [planOffset, setPlanOffset] = useState(0);
  const [mapping, setMapping] = useState("");
  const [mappingOffset, setMappingOffset] = useState(0);
  const [runId, setRunId] = useState(search.get("run") ?? "");
  const [loadId, setLoadId] = useState("");
  const owner = session.data?.user?.id;
  const active = !!session.data?.authenticated;
  const experiments = useQuery({
    queryKey: ["experiments", owner, experimentOffset],
    enabled: active,
    queryFn: ({ signal }) =>
      apiGet("/experiments", { signal, query: { limit: 20, offset: experimentOffset } }),
  });
  const plans = useQuery({
    queryKey: ["analysisPlans", owner, experiment, planOffset],
    enabled: active && !!experiment,
    queryFn: ({ signal }) =>
      apiGet("/experiments/{identifier}/plan-versions", {
        signal,
        params: { identifier: experiment },
        query: { limit: 20, offset: planOffset },
      }),
  });
  const datasets = useQuery({
    queryKey: ["datasets", owner, datasetOffset],
    enabled: active,
    queryFn: ({ signal }) =>
      apiGet("/datasets", { signal, query: { limit: 20, offset: datasetOffset } }),
  });
  const detail = useQuery({
    queryKey: ["dataset", owner, dataset],
    enabled: active && !!dataset,
    queryFn: ({ signal }) =>
      apiGet("/datasets/{identifier}", { signal, params: { identifier: dataset } }),
  });
  const mappings = useQuery({
    queryKey: ["mappings", owner, version, mappingOffset],
    enabled: active && !!version,
    queryFn: ({ signal }) =>
      apiGet("/dataset-versions/{identifier}/mapping", {
        signal,
        params: { identifier: version },
        query: { limit: 20, offset: mappingOffset },
      }),
  });
  const selectedPlan = plans.data?.plan_versions.find((p) => p.id === planId);
  const selectedMapping = mappings.data?.mappings.find((m) => m.id === mapping);
  const run = useQuery({
    queryKey: ["analysisRun", owner, runId],
    enabled: active && !!runId,
    queryFn: ({ signal }) =>
      apiGet("/runs/{identifier}", { signal, params: { identifier: runId } }),
    refetchInterval: (q) =>
      !q.state.error &&
      q.state.data &&
      ["queued", "running"].includes(q.state.data.status)
        ? 1000
        : false,
  });
  const queryError =
    experiments.error ?? plans.error ?? datasets.error ?? detail.error ?? mappings.error;
  const placeholder: [string, string] = ["", w("choose")];
  return (
    <div className="min-w-0 space-y-6">
      <PageHeading
        title={t(mode === "quality" ? "qualityTitle" : "frequentistTitle")}
        description={t("description")}
      />
      {session.isPending ? (
        <LoadingState />
      ) : session.error ? (
        <ErrorState error={session.error} onRetry={() => void session.refetch()} />
      ) : !active ? (
        <p>{w("signInToWrite")}</p>
      ) : (
        <>
          <Panel title={t("inputs")}>
            <p className="text-sm text-muted-foreground">{t("inputNote")}</p>
            {queryError && <ErrorState error={queryError} />}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Choice
                  label={w("chooseExperiment")}
                  value={experiment}
                  onChange={(v) => {
                    setExperiment(v);
                    setPlanId("");
                    setPlanOffset(0);
                  }}
                  options={[
                    placeholder,
                    ...(experiments.data?.experiments.map(
                      (e) => [e.id, e.name] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={experimentOffset}
                  count={experiments.data?.experiments.length ?? 0}
                  onChange={setExperimentOffset}
                />
              </div>
              <div className="space-y-2">
                <Choice
                  label={t("planVersion")}
                  value={planId}
                  onChange={setPlanId}
                  options={[
                    placeholder,
                    ...(plans.data?.plan_versions.map(
                      (p) =>
                        [
                          p.id,
                          w("version", { version: p.version }) +
                            w("separator") +
                            w(p.locked_at ? "locked" : "draft"),
                        ] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={planOffset}
                  count={plans.data?.plan_versions.length ?? 0}
                  onChange={(v) => {
                    setPlanOffset(v);
                    setPlanId("");
                  }}
                />
              </div>
              <div className="space-y-2">
                <Choice
                  label={t("dataset")}
                  value={dataset}
                  onChange={(v) => {
                    setDataset(v);
                    setVersion("");
                    setMapping("");
                    setMappingOffset(0);
                  }}
                  options={[
                    placeholder,
                    ...(datasets.data?.datasets.map(
                      (d) => [d.id, d.name] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={datasetOffset}
                  count={datasets.data?.datasets.length ?? 0}
                  onChange={setDatasetOffset}
                />
              </div>
              <Choice
                label={w("datasetVersion")}
                value={version}
                onChange={(v) => {
                  setVersion(v);
                  setMapping("");
                  setMappingOffset(0);
                }}
                options={[
                  placeholder,
                  ...(detail.data?.versions.map(
                    (v) =>
                      [
                        v.id,
                        w("versionRows", { version: v.version, rows: v.row_count }),
                      ] as [string, string],
                  ) ?? []),
                ]}
              />
              <div className="space-y-2">
                <Choice
                  label={t("mapping")}
                  value={mapping}
                  onChange={setMapping}
                  options={[
                    placeholder,
                    ...(mappings.data?.mappings.map(
                      (m) => [m.id, m.id] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={mappingOffset}
                  count={mappings.data?.mappings.length ?? 0}
                  onChange={(v) => {
                    setMappingOffset(v);
                    setMapping("");
                  }}
                />
              </div>
            </div>
            {detail.data && (
              <p className="mt-3 text-sm">
                {w(detail.data.dataset.classification)}
                {detail.data.dataset.classification === "synthetic" && (
                  <StatusBadge kind="synthetic" />
                )}
              </p>
            )}
            {selectedMapping && (
              <details className="mt-3">
                <summary>{t("mappingDetails")}</summary>
                <pre tabIndex={0} className="overflow-auto text-xs">
                  {JSON.stringify(selectedMapping.mapping, null, 2)}
                </pre>
              </details>
            )}
          </Panel>
          {selectedPlan && selectedMapping && version && experiment ? (
            <AnalysisControls
              key={`${mode}-${planId}-${version}-${mapping}`}
              mode={mode}
              experiment={experiment}
              plan={selectedPlan}
              version={version}
              mapping={selectedMapping}
              onQueued={setRunId}
            />
          ) : (
            <EmptyState title={t("selectInputs")} />
          )}
          <Panel title={t("loadRun")}>
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                setRunId(loadId);
              }}
            >
              <Field
                label={t("runId")}
                required
                pattern="[a-fA-F0-9-]{36}"
                value={loadId}
                onChange={(e) => setLoadId(e.target.value)}
              />
              <Button type="submit">{t("loadRun")}</Button>
            </form>
          </Panel>
          {runId &&
            (run.isPending ? (
              <LoadingState />
            ) : run.error ? (
              <ErrorState error={run.error} onRetry={() => void run.refetch()} />
            ) : (
              <RunReport run={run.data} />
            ))}
        </>
      )}
    </div>
  );
}

export function AnalysisControls({
  mode,
  experiment,
  plan,
  version,
  mapping,
  onQueued,
}: {
  mode: "quality" | "frequentist";
  experiment: string;
  plan: Schemas["PlanView"];
  version: string;
  mapping: Schemas["MappingInfo"];
  onQueued: (id: string) => void;
}) {
  const t = useTranslations("Analysis");
  const w = useTranslations("Workspace");
  const locale = useLocale();
  const [seed, setSeed] = useState(0);
  const [alpha, setAlpha] = useState("");
  const [confirmation, setConfirmation] = useState(true);
  const [covariates, setCovariates] = useState<string[]>([]);
  const metrics = useMemo(
    () => [
      plan.plan.primary_metric,
      ...plan.plan.secondary_metrics,
      ...plan.plan.guardrail_metrics,
    ],
    [plan],
  );
  const [analyses, setAnalyses] = useState<Schemas["MetricAnalysis"][]>(() =>
    metrics.map((m) => ({
      metric_key: m.key,
      method: plan.plan.analysis_method as Schemas["MetricAnalysis"]["method"],
      ci_method: "newcombe",
      bootstrap_method: "BCa",
      n_resamples: 10000,
    })),
  );
  const mutate = useMutation({
    mutationFn: () => {
      const request: Schemas["RunRequest"] = {
        run_type: mode,
        plan_version_id: plan.id,
        dataset_version_id: version,
        mapping_id: mapping.id,
        seed,
        locale,
        confirmatory_requested: confirmation,
        pre_treatment_covariates: mode === "frequentist" ? covariates : [],
        ...(alpha !== "" ? { alpha: Number(alpha) } : {}),
        ...(mode === "frequentist"
          ? { analyses, pre_treatment_covariates: covariates }
          : {}),
      };
      return apiWrite<Schemas["RunView"]>(
        "/experiments/{identifier}/runs",
        "POST",
        request,
        { identifier: experiment },
      );
    },
    onSuccess: (run) => onQueued(run.id),
  });
  function update(index: number, patch: Partial<Schemas["MetricAnalysis"]>) {
    setAnalyses(analyses.map((a, i) => (i === index ? { ...a, ...patch } : a)));
  }
  return (
    <Panel title={t("settings")}>
      <p className="text-sm text-muted-foreground">{t("explorationNote")}</p>
      <p className="break-all font-mono text-xs">
        {plan.content_hash ?? plan.current_hash}
      </p>
      <form
        className="mt-4 space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          mutate.mutate();
        }}
      >
        <fieldset disabled={mutate.isPending} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label={t("seed")}
              type="number"
              min={0}
              max={Number.MAX_SAFE_INTEGER}
              step={1}
              required
              value={seed}
              onChange={(e) => setSeed(e.target.valueAsNumber)}
            />
            {mode === "frequentist" && (
              <Field
                label={t("alphaOverride")}
                type="number"
                min={0.000001}
                max={0.2}
                step="any"
                value={alpha}
                onChange={(e) => setAlpha(e.target.value)}
              />
            )}
          </div>
          {mode === "frequentist" && (
            <>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={confirmation}
                  onChange={(e) => setConfirmation(e.target.checked)}
                />
                {t("requestConfirmation")}
              </label>
              {analyses.map((analysis, i) => (
                <fieldset
                  key={analysis.metric_key}
                  className="space-y-3 rounded border p-3"
                >
                  <legend className="px-2">
                    {metrics[i].name}
                    {w("separator")}
                    {analysis.metric_key}
                  </legend>
                  <Choice
                    label={t("metricMethod", { metric: analysis.metric_key })}
                    value={analysis.method}
                    onChange={(v) =>
                      update(i, { method: v as Schemas["MetricAnalysis"]["method"] })
                    }
                    options={METHODS.map((m) => [m, w(`methods.${m}`)])}
                  />
                  {analysis.method === "two_proportion_ztest" && (
                    <Choice
                      label={t("ciMethod")}
                      value={analysis.ci_method ?? "newcombe"}
                      onChange={(v) => update(i, { ci_method: v as "newcombe" | "wald" })}
                      options={[
                        ["newcombe", t("newcombe")],
                        ["wald", t("wald")],
                      ]}
                    />
                  )}
                  {["bootstrap_ci", "permutation_test"].includes(analysis.method) && (
                    <Field
                      label={t("resamples")}
                      type="number"
                      required
                      min={1000}
                      max={20000}
                      step={1}
                      value={analysis.n_resamples ?? 10000}
                      onChange={(e) => update(i, { n_resamples: e.target.valueAsNumber })}
                    />
                  )}
                  {analysis.method === "bootstrap_ci" && (
                    <Choice
                      label={t("bootstrapMethod")}
                      value={analysis.bootstrap_method ?? "BCa"}
                      onChange={(v) =>
                        update(i, { bootstrap_method: v as "BCa" | "percentile" })
                      }
                      options={[
                        ["BCa", t("bca")],
                        ["percentile", t("percentile")],
                      ]}
                    />
                  )}
                </fieldset>
              ))}
              <fieldset className="rounded border p-3">
                <legend>{t("preTreatment")}</legend>
                <p className="text-sm text-muted-foreground">{t("covariateNote")}</p>
                {[
                  ...new Set([
                    ...(mapping.mapping.covariates ?? []),
                    ...(mapping.mapping.pre_experiment_metrics ?? []),
                  ]),
                ].map((c) => (
                  <label key={c} className="mr-4 inline-flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={covariates.includes(c)}
                      onChange={(e) =>
                        setCovariates(
                          e.target.checked
                            ? [...covariates, c]
                            : covariates.filter((v) => v !== c),
                        )
                      }
                    />
                    {c}
                  </label>
                ))}
              </fieldset>
            </>
          )}
          <Button type="submit">{t("enqueue")}</Button>
        </fieldset>
      </form>
      {mutate.error && <ErrorState error={mutate.error} />}{" "}
      {mutate.data && (
        <p role="status" className="break-all">
          {t("queuedId", { id: mutate.data.id })}
        </p>
      )}
    </Panel>
  );
}

export function RunReport({ run }: { run: Schemas["RunView"] }) {
  const t = useTranslations("Analysis");
  const w = useTranslations("Workspace");
  const output = run.result;
  return (
    <Panel title={t("runReport")}>
      <p className="break-all font-mono text-xs">{run.id}</p>
      <p role="status">
        {t(`states.${run.status as "queued" | "running" | "succeeded" | "failed"}`)}
      </p>
      <p>{w(run.classification)}</p>
      {run.classification === "synthetic" && <StatusBadge kind="synthetic" />}
      {run.classification === "observational" && (
        <p className="text-warning">{t("observationalNote")}</p>
      )}
      {run.status === "failed" && (
        <p role="alert" className="text-danger">
          {t("failed", { code: run.error_code ?? t("unknownFailure") })}
        </p>
      )}
      {output && (
        <div className="mt-4 space-y-5">
          <QualityDashboard report={output.quality} />
          {run.run_type === "frequentist" && (
            <StatusBadge kind={output.confirmatory ? "confirmatory" : "exploratory"} />
          )}
          {!!output.not_confirmatory_reasons.length && (
            <div className="rounded border border-warning p-3">
              <p>{t("confirmationReasons")}</p>
              <ul className="list-inside list-disc font-mono text-xs">
                {output.not_confirmatory_reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </div>
          )}
          <p className="text-sm text-muted-foreground">{t("pointwiseNote")}</p>
          {output.comparisons.map((comparison, i) => (
            <ComparisonResult
              key={`${comparison.metric_key}-${comparison.treatment}-${i}`}
              comparison={comparison}
            />
          ))}
          {!!output.warnings.length && (
            <div lang="en" className="text-warning">
              {output.warnings.map((message) => (
                <p key={message}>{message}</p>
              ))}
            </div>
          )}
          <details>
            <summary>{t("families")}</summary>
            <pre tabIndex={0} className="overflow-auto text-xs">
              {JSON.stringify(output.families, null, 2)}
            </pre>
          </details>
          <details>
            <summary>{t("provenance")}</summary>
            <pre tabIndex={0} className="overflow-auto text-xs">
              {JSON.stringify(
                {
                  parameters: run.parameters,
                  analyses: run.analyses,
                  provenance: output.provenance,
                  started_at: run.started_at,
                  finished_at: run.finished_at,
                  duration_ms: run.duration_ms,
                },
                null,
                2,
              )}
            </pre>
          </details>
        </div>
      )}
    </Panel>
  );
}

export function ComparisonResult({ comparison }: { comparison: Schemas["Comparison"] }) {
  const t = useTranslations("Analysis");
  const locale = useLocale();
  const result = comparison.result;
  function number(value: number | null | undefined): string {
    if (value == null) return t("unavailable");
    return new Intl.NumberFormat(locale, {
      maximumSignificantDigits: 7,
      notation: value !== 0 && Math.abs(value) < 0.0001 ? "scientific" : "standard",
    }).format(value);
  }
  if (!result)
    return (
      <Panel title={comparison.metric_key}>
        <p role="status">
          {t("notEstimable", { code: comparison.error ?? t("unavailable") })}
        </p>
      </Panel>
    );
  const interval = result.confidence_interval;
  const additive = [
    "two_proportion_ztest",
    "welch_t",
    "student_t",
    "bootstrap_mean_difference",
    "permutation_mean_difference",
  ].includes(result.method.id);
  const estimate = additive
    ? (result.lift?.absolute.estimate ??
      (["bootstrap_mean_difference", "permutation_mean_difference"].includes(
        result.method.id,
      )
        ? result.statistic?.value
        : null))
    : null;
  const binary = result.method.id === "two_proportion_ztest";
  return (
    <Panel
      title={t("comparisonTitle", {
        metric: comparison.metric_key,
        treatment: comparison.treatment,
      })}
    >
      <p>{t(`roles.${comparison.role}`)}</p>
      <p className="font-mono text-xs">{result.method.id}</p>
      <p lang="en">{result.estimand}</p>
      <dl className="my-3 grid gap-3 sm:grid-cols-2">
        <div>
          <dt>{t("rawP")}</dt>
          <dd className="tabular">{number(result.p_value)}</dd>
        </div>
        <div>
          <dt>{t("adjustedP")}</dt>
          <dd className="tabular">
            {number(
              typeof result.extra?.adjusted_p_value === "number"
                ? result.extra.adjusted_p_value
                : null,
            )}
          </dd>
        </div>
        {result.statistic && (
          <div>
            <dt>{result.statistic.name}</dt>
            <dd>{number(result.statistic.value)}</dd>
          </div>
        )}
        {result.effect_size && (
          <div>
            <dt>{result.effect_size.name}</dt>
            <dd>{number(result.effect_size.value)}</dd>
          </div>
        )}
        {additive && (
          <div>
            <dt>{t("difference")}</dt>
            <dd>{number(estimate)}</dd>
          </div>
        )}
        {interval && (
          <div>
            <dt>{t("interval", { level: interval.level * 100 })}</dt>
            <dd className="font-mono text-xs">{interval.method}</dd>
            {result.method.id === "mann_whitney_u" && (
              <dd>
                {t("rankInterval")}
                {typeof result.extra?.hodges_lehmann_shift === "number"
                  ? number(result.extra.hodges_lehmann_shift)
                  : ""}
              </dd>
            )}
            <dd>
              {t("bounds", {
                lower: interval.lower == null ? t("unbounded") : number(interval.lower),
                upper: interval.upper == null ? t("unbounded") : number(interval.upper),
              })}
            </dd>
          </div>
        )}
        <div>
          <dt>{t("practical")}</dt>
          <dd>{t(`practicalValues.${result.practical_significance}`)}</dd>
        </div>
        <div>
          <dt>{t("missing")}</dt>
          <dd>{comparison.missing_outcomes_excluded ?? 0}</dd>
        </div>
      </dl>
      {additive &&
        interval &&
        estimate != null &&
        interval.lower != null &&
        interval.upper != null && (
          <IntervalPlot
            title={t("effectPlot")}
            axis={t(binary ? "probabilityDifference" : "meanDifference")}
            format={binary ? "percentagePoints" : "number"}
            valueSignificantDigits={7}
            level={interval.level}
            pointwise={true}
            rows={[
              {
                key: comparison.metric_key,
                label: comparison.treatment,
                estimate,
                lower: interval.lower,
                upper: interval.upper,
              },
            ]}
          />
        )}
      {!!result.arms.length &&
        result.arms.every(
          (a) =>
            a.successes != null &&
            a.mean != null &&
            a.mean >= 0 &&
            a.mean <= 1 &&
            a.n > 0,
        ) && (
          <RateByVariant
            title={t("rates")}
            axis={t("conversion")}
            significantDigits={7}
            variants={result.arms.map((a) => ({
              key: a.key,
              label: a.key,
              rate: a.mean!,
              n: a.n,
            }))}
          />
        )}

      {result.interpretation && (
        <div lang={result.interpretation.locale}>
          <h3 className="font-medium">{t("interpretation")}</h3>
          <p>{result.interpretation.statistical}</p>
          {result.interpretation.business && <p>{result.interpretation.business}</p>}
        </div>
      )}
      <div lang="en" className="space-y-2 text-sm">
        {!!result.assumptions.length && (
          <ul className="list-inside list-disc">
            {result.assumptions.map((a) => (
              <li key={a.id}>
                {a.description}
                {a.evidence ? ` — ${a.evidence}` : ""}
              </li>
            ))}
          </ul>
        )}
        {[...result.warnings, ...result.limitations].map((message, i) => (
          <p className="text-warning" key={i}>
            {message}
          </p>
        ))}
      </div>
      <details>
        <summary>{t("fullResult")}</summary>
        <pre tabIndex={0} className="overflow-auto text-xs">
          {JSON.stringify(result, null, 2)}
        </pre>
      </details>
    </Panel>
  );
}

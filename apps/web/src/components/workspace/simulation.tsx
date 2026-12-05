"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiWrite, type Schemas } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/feedback/status-badge";
import { LoadingState } from "@/components/feedback/loading-state";
import { ErrorState } from "@/components/feedback/error-state";
import { Field, Choice, Panel, PageHeading } from "./fields";

type Scenario = "binary" | "continuous" | "peeking";
export function SimulationLab() {
  const t = useTranslations("Simulation");
  const w = useTranslations("Workspace");
  const session = useSession();
  const [scenario, setScenario] = useState<Scenario>("binary");
  const [jobId, setJobId] = useState("");
  const [loadId, setLoadId] = useState("");
  const active = !!session.data?.authenticated;
  const job = useQuery({
    queryKey: ["simulation", session.data?.user?.id, jobId],
    enabled: active && !!jobId,
    queryFn: ({ signal }) =>
      apiGet("/simulations/{identifier}", { signal, params: { identifier: jobId } }),
    refetchInterval: (q) =>
      !q.state.error &&
      q.state.data &&
      ["queued", "running"].includes(q.state.data.status)
        ? 1000
        : false,
  });
  return (
    <div className="min-w-0 space-y-6">
      <PageHeading title={t("title")} description={t("description")} />
      <StatusBadge kind="synthetic" />
      <p>{t("educational")}</p>
      {session.isPending ? (
        <LoadingState />
      ) : session.error ? (
        <ErrorState error={session.error} />
      ) : !active ? (
        <p>{w("signInToWrite")}</p>
      ) : (
        <>
          <Choice
            label={t("scenario")}
            value={scenario}
            onChange={(v) => setScenario(v as Scenario)}
            options={[
              ["binary", t("binary")],
              ["continuous", t("continuous")],
              ["peeking", t("peeking")],
            ]}
          />
          <SimulationForm key={scenario} scenario={scenario} onQueued={setJobId} />
          <Panel title={t("load")}>
            <form
              className="flex flex-wrap items-end gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                setJobId(loadId);
              }}
            >
              <Field
                label={t("jobId")}
                required
                pattern="[a-fA-F0-9-]{36}"
                value={loadId}
                onChange={(e) => setLoadId(e.target.value)}
              />
              <Button type="submit">{t("load")}</Button>
            </form>
          </Panel>
          {jobId &&
            (job.isPending ? (
              <LoadingState />
            ) : job.error ? (
              <ErrorState error={job.error} onRetry={() => void job.refetch()} />
            ) : (
              <SimulationReport job={job.data} />
            ))}
        </>
      )}
    </div>
  );
}
export function SimulationForm({
  scenario,
  onQueued,
}: {
  scenario: Scenario;
  onQueued: (id: string) => void;
}) {
  const t = useTranslations("Simulation");
  const a = useTranslations("Analysis");
  const [values, setValues] = useState({
    replications: 200,
    seed: 0,
    alpha: 0.05,
    n_control: 100,
    n_treatment: 100,
    baseline: 0.1,
    effect: 0,
    mean: 1,
    sd: 1,
    sd_ratio: 1,
    lognormal_sigma: 1,
    n_per_arm: 1000,
    looks: 5,
  });
  const [distribution, setDistribution] = useState<"normal" | "lognormal" | "poisson">(
    "normal",
  );
  const [method, setMethod] = useState<"welch" | "student">("welch");
  const [ci, setCi] = useState<"newcombe" | "wald">("newcombe");
  function field(
    key: keyof typeof values,
    min: number,
    max: number,
    step: number | string = "any",
  ) {
    return (
      <Field
        key={key}
        label={t(key)}
        type="number"
        required
        min={min}
        max={max}
        step={step}
        value={values[key]}
        onChange={(e) => setValues({ ...values, [key]: e.target.valueAsNumber })}
      />
    );
  }
  const mutation = useMutation({
    mutationFn: () => {
      const common = {
        replications: values.replications,
        seed: values.seed,
        alpha: values.alpha,
      };
      const request:
        | Schemas["BinarySimulation"]
        | Schemas["ContinuousSimulation"]
        | Schemas["PeekingSimulation"] =
        scenario === "binary"
          ? {
              ...common,
              scenario,
              n_control: values.n_control,
              n_treatment: values.n_treatment,
              baseline: values.baseline,
              effect: values.effect,
              ci_method: ci,
            }
          : scenario === "continuous"
            ? {
                ...common,
                scenario,
                n_control: values.n_control,
                n_treatment: values.n_treatment,
                distribution,
                method,
                mean: values.mean,
                effect: values.effect,
                sd: distribution === "normal" ? values.sd : 1,
                sd_ratio: distribution === "poisson" ? 1 : values.sd_ratio,
                lognormal_sigma:
                  distribution === "lognormal" ? values.lognormal_sigma : 1,
              }
            : {
                ...common,
                scenario,
                n_per_arm: values.n_per_arm,
                looks: values.looks,
                baseline: values.baseline,
              };
      return apiWrite<Schemas["SimulationView"]>("/simulations", "POST", request);
    },
    onSuccess: (job) => onQueued(job.id),
  });
  return (
    <Panel title={t("settings")}>
      <p className="text-sm text-muted-foreground">{t("budget")}</p>
      {scenario === "peeking" && <p className="text-warning">{t("peekingWarning")}</p>}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate();
        }}
        className="space-y-4"
      >
        <fieldset disabled={mutation.isPending} className="grid gap-4 sm:grid-cols-2">
          {field("replications", 100, 20000, 1)}
          {field("seed", 0, Number.MAX_SAFE_INTEGER, 1)}
          {field("alpha", 0.000001, 0.2)}
          {scenario !== "peeking" ? (
            <>
              {field("n_control", 30, 10000, 1)}
              {field("n_treatment", 30, 10000, 1)}
              {field("effect", -1000000, 1000000)}
            </>
          ) : (
            <>
              {field("n_per_arm", 60, 10000, 1)}
              {field("looks", 2, 20, 1)}
            </>
          )}
          {scenario !== "continuous" && field("baseline", 0.000001, 0.999999)}
          {scenario === "binary" && (
            <Choice
              label={a("ciMethod")}
              value={ci}
              onChange={(v) => setCi(v as typeof ci)}
              options={[
                ["newcombe", a("newcombe")],
                ["wald", a("wald")],
              ]}
            />
          )}
          {scenario === "continuous" && (
            <>
              <Choice
                label={t("distribution")}
                value={distribution}
                onChange={(v) => setDistribution(v as typeof distribution)}
                options={[
                  ["normal", t("normal")],
                  ["lognormal", t("lognormal")],
                  ["poisson", t("poisson")],
                ]}
              />
              <Choice
                label={t("method")}
                value={method}
                onChange={(v) => setMethod(v as typeof method)}
                options={[
                  ["welch", t("welch")],
                  ["student", t("student")],
                ]}
              />
              {field("mean", distribution === "normal" ? -1000000 : 0.000001, 1000000)}
              {distribution === "normal" && field("sd", 0.000001, 1000000)}
              {distribution !== "poisson" && field("sd_ratio", 0.05, 20)}
              {distribution === "lognormal" && field("lognormal_sigma", 0.05, 2)}
            </>
          )}
        </fieldset>
        <Button type="submit" disabled={mutation.isPending}>
          {t("enqueue")}
        </Button>
      </form>
      {mutation.error && <ErrorState error={mutation.error} />}{" "}
      {mutation.data && (
        <p role="status" className="break-all">
          {a("queuedId", { id: mutation.data.id })}
        </p>
      )}
    </Panel>
  );
}
export function SimulationReport({ job }: { job: Schemas["SimulationView"] }) {
  const t = useTranslations("Simulation");
  const a = useTranslations("Analysis");
  const locale = useLocale();
  const number = (v: number | null | undefined) =>
    v == null
      ? a("unavailable")
      : new Intl.NumberFormat(locale, { maximumSignificantDigits: 7 }).format(v);
  return (
    <Panel title={t("report")}>
      <StatusBadge kind="synthetic" />
      <p className="break-all font-mono text-xs">{job.id}</p>
      <p role="status">{a(`states.${job.status}`)}</p>
      {job.status === "failed" && (
        <p role="alert" className="text-danger">
          {a("failed", { code: job.error_code ?? a("unknownFailure") })}
        </p>
      )}
      {job.result && (
        <>
          <p>
            {t("summary", {
              replications: job.result.result.replications,
              seed: job.result.result.seed,
            })}
          </p>
          <p>{t("uncertainty")}</p>
          <div
            role="region"
            aria-label={t("tableCaption")}
            tabIndex={0}
            className="overflow-x-auto"
          >
            <table className="w-full text-left text-sm">
              <caption className="mb-2 text-left">{t("tableCaption")}</caption>
              <thead>
                <tr>
                  {(["metric", "estimate", "mcse", "target", "band"] as const).map(
                    (k) => (
                      <th key={k} scope="col" className="p-2">
                        {t(k)}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {job.result.result.estimates.map((e) => (
                  <tr key={e.name} className="border-t">
                    <th scope="row" className="p-2">
                      {t(`metrics.${e.name as "rejection_rate"}`)}
                    </th>
                    <td className="p-2 tabular">{number(e.estimate)}</td>
                    <td className="p-2 tabular">{number(e.mc_standard_error)}</td>
                    <td className="p-2 tabular">{number(e.target)}</td>
                    <td className="p-2 tabular">
                      {e.lower_band == null || e.upper_band == null
                        ? a("unavailable")
                        : a("bounds", {
                            lower: number(e.lower_band),
                            upper: number(e.upper_band),
                          })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div lang="en" className="space-y-2 text-sm text-warning">
            {[...job.result.warnings, ...job.result.result.notes].map((v, i) => (
              <p key={i}>{v}</p>
            ))}
          </div>
          <details>
            <summary>{a("provenance")}</summary>
            <pre tabIndex={0} className="overflow-auto text-xs">
              {JSON.stringify(
                {
                  parameters: job.parameters,
                  provenance: job.result.provenance,
                  created_at: job.created_at,
                  started_at: job.started_at,
                  finished_at: job.finished_at,
                },
                null,
                2,
              )}
            </pre>
          </details>
        </>
      )}
    </Panel>
  );
}

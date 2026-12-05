"use client";
import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiWrite, type Schemas } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import {
  emptyPlan,
  emptyMetric,
  allocationValid,
  METHODS,
  type Plan,
  type Metric,
} from "@/lib/plan";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { Area, Choice, Field, PageHeading, Pagination, Panel } from "./fields";

export function Designer() {
  const t = useTranslations("Workspace");
  const session = useSession();
  const search = useSearchParams();
  const [id, setId] = useState(search.get("experiment") ?? "");
  const [offset, setOffset] = useState(0);
  const listing = useQuery({
    queryKey: ["experiments", session.data?.user?.id, offset],
    enabled: !!session.data?.authenticated,
    queryFn: ({ signal }) =>
      apiGet("/experiments", { signal, query: { limit: 20, offset } }),
  });
  const detail = useQuery({
    queryKey: ["experiment", session.data?.user?.id, id],
    enabled: !!id && !!session.data?.authenticated,
    queryFn: ({ signal }) =>
      apiGet("/experiments/{identifier}", { signal, params: { identifier: id } }),
  });
  return (
    <div className="space-y-6">
      <PageHeading title={t("designer")} description={t("designerDescription")} />
      <p className="text-sm text-muted-foreground">{t("preregistrationNote")}</p>
      {session.isPending ? (
        <LoadingState />
      ) : !session.data?.authenticated ? (
        <p>{t("signInToWrite")}</p>
      ) : (
        <>
          <Panel title={t("experiments")}>
            {listing.error ? (
              <ErrorState error={listing.error} onRetry={() => void listing.refetch()} />
            ) : (
              <>
                <Choice
                  label={t("chooseExperiment")}
                  value={id}
                  onChange={setId}
                  options={[
                    ["", t("newExperiment")],
                    ...(id && !listing.data?.experiments.some((e) => e.id === id)
                      ? [[id, detail.data?.experiment.name ?? id] as [string, string]]
                      : []),
                    ...(listing.data?.experiments.map(
                      (e) => [e.id, e.name] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={offset}
                  count={listing.data?.experiments.length ?? 0}
                  onChange={setOffset}
                />
              </>
            )}
          </Panel>
          {id && detail.isPending ? (
            <LoadingState />
          ) : detail.error ? (
            <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
          ) : (
            <PlanEditor
              key={
                id +
                "-" +
                (detail.data?.latest_plan.version ?? 0) +
                "-" +
                (detail.data?.latest_plan.current_hash ?? "new")
              }
              detail={id ? detail.data : undefined}
              onCreated={setId}
            />
          )}
          {id && detail.data && (
            <PlanHistory id={id} current={detail.data.latest_plan.version} />
          )}
        </>
      )}
    </div>
  );
}

export function MetricFields({
  metric,
  onChange,
  title,
  guardrail = false,
}: {
  metric: Metric;
  onChange: (m: Metric) => void;
  title: string;
  guardrail?: boolean;
}) {
  const t = useTranslations("Workspace");
  return (
    <fieldset className="space-y-3 rounded border p-4">
      <legend className="px-2 font-medium">{title}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field
          label={t("metricKey")}
          required
          pattern="[a-z][a-z0-9_]{0,63}"
          value={metric.key}
          onChange={(e) => onChange({ ...metric, key: e.target.value })}
        />
        <Field
          label={t("metricName")}
          required
          value={metric.name}
          onChange={(e) => onChange({ ...metric, name: e.target.value })}
        />
        <Choice
          label={t("metricType")}
          value={metric.type}
          onChange={(v) => onChange({ ...metric, type: v as Metric["type"] })}
          options={[
            ["binary", t("binary")],
            ["continuous", t("continuous")],
            ["count", t("count")],
          ]}
        />
        <Choice
          label={t("direction")}
          value={metric.direction ?? "increase"}
          onChange={(v) => onChange({ ...metric, direction: v as Metric["direction"] })}
          options={[
            ["increase", t("increase")],
            ["decrease", t("decrease")],
          ]}
        />
        <Field
          label={t("metricColumn")}
          required
          pattern="[a-z0-9_]{1,128}"
          value={metric.column ?? ""}
          onChange={(e) => onChange({ ...metric, column: e.target.value })}
        />
        <Field
          label={t("unit")}
          value={metric.unit ?? ""}
          onChange={(e) => onChange({ ...metric, unit: e.target.value || null })}
        />
        {guardrail && (
          <Field
            label={t("tolerance")}
            type="number"
            min={0}
            step="any"
            required
            value={metric.tolerance ?? ""}
            onChange={(e) => onChange({ ...metric, tolerance: e.target.valueAsNumber })}
          />
        )}
      </div>
    </fieldset>
  );
}

export function PlanEditor({
  detail,
  onCreated,
}: {
  detail?: Schemas["ExperimentDetail"];
  onCreated: (id: string) => void;
}) {
  const t = useTranslations("Workspace");
  const cache = useQueryClient();
  const saved = detail?.latest_plan;
  const [plan, setPlan] = useState<Plan>(saved?.plan ?? emptyPlan());
  const [reason, setReason] = useState("");
  const [fork, setFork] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [invalid, setInvalid] = useState(false);
  const frozen = !!saved?.locked_at && !fork;
  const archived = detail?.experiment.status === "archived";
  function update(p: Plan) {
    setPlan(p);
    setDirty(true);
  }
  const save = useMutation({
    mutationFn: async () => {
      if (!detail)
        return apiWrite<Schemas["ExperimentDetail"]>("/experiments", "POST", {
          plan,
        } satisfies Schemas["ExperimentCreate"]);
      const path = fork
        ? "/experiments/{identifier}/plan-versions"
        : `/experiments/{identifier}/plan-versions/${saved!.version}`;
      return apiWrite<Schemas["PlanView"]>(
        path,
        fork ? "POST" : "PATCH",
        {
          plan,
          change_reason: reason,
          ...(fork ? {} : { expected_hash: saved!.current_hash }),
        },
        { identifier: detail.experiment.id },
      );
    },
    onSuccess: async (data) => {
      setDirty(false);
      if ("experiment" in data) onCreated(data.experiment.id);
      await cache.invalidateQueries({ queryKey: ["experiment"] });
      await cache.invalidateQueries({ queryKey: ["experiments"] });
      await cache.invalidateQueries({ queryKey: ["plans"] });
    },
  });
  const lock = useMutation({
    mutationFn: () =>
      apiWrite<Schemas["PlanView"]>(
        `/experiments/{identifier}/plan-versions/${saved!.version}/lock`,
        "POST",
        { expected_hash: saved!.current_hash },
        { identifier: detail!.experiment.id },
      ),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["experiment"] }),
  });
  const busy = save.isPending || lock.isPending;
  return (
    <Panel title={t(saved ? "editPlan" : "newExperiment")}>
      {saved && (
        <div className="space-y-2 text-sm">
          <p>
            {t(saved.locked_at ? "locked" : "draft")}
            {t("separator")}
            {t("version", { version: saved.version })}
          </p>
          <p className="break-all font-mono">
            {saved.content_hash ?? saved.current_hash}
          </p>
          {saved.locked_at && <p>{saved.locked_at}</p>}
          {!fork && !archived && (
            <Button variant="outline" onClick={() => setFork(true)}>
              {t("newVersion")}
            </Button>
          )}
        </div>
      )}
      <form
        className="space-y-5"
        onSubmit={(e) => {
          e.preventDefault();
          const bad = !allocationValid(plan);
          setInvalid(bad);
          if (!bad) save.mutate();
        }}
      >
        <fieldset disabled={busy || frozen || archived} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              label={t("planName")}
              required
              maxLength={200}
              value={plan.name}
              onChange={(e) => update({ ...plan, name: e.target.value })}
            />
            {["randomization_unit", "analysis_unit", "target_population"].map((key) => (
              <Field
                key={key}
                label={t(
                  key as "randomization_unit" | "analysis_unit" | "target_population",
                )}
                required={key !== "target_population"}
                value={String(plan[key as keyof Plan] ?? "")}
                onChange={(e) => update({ ...plan, [key]: e.target.value })}
              />
            ))}
          </div>
          {[
            "description",
            "business_objective",
            "hypothesis_null",
            "hypothesis_alternative",
            "stopping_rules",
          ].map((key) => (
            <Area
              key={key}
              label={t(
                key as
                  | "description"
                  | "business_objective"
                  | "hypothesis_null"
                  | "hypothesis_alternative"
                  | "stopping_rules",
              )}
              required={key.startsWith("hypothesis_")}
              value={String(plan[key as keyof Plan] ?? "")}
              onChange={(value) => update({ ...plan, [key]: value })}
            />
          ))}
          <div className="grid gap-4 sm:grid-cols-2">
            {(["inclusion_criteria", "exclusion_criteria"] as const).map((key) => (
              <Area
                key={key}
                label={t(key)}
                value={(plan[key] ?? []).join("\n")}
                onChange={(value) => update({ ...plan, [key]: value.split("\n") })}
              />
            ))}
          </div>
          <fieldset className="space-y-4 rounded border p-4">
            <legend className="px-2 font-medium">{t("arms")}</legend>
            <p className="text-sm text-muted-foreground">{t("allocationNote")}</p>
            {plan.arms.map((arm, i) => (
              <div className="grid gap-3 rounded border p-3 sm:grid-cols-2" key={i}>
                <Field
                  label={t("armKey", { index: i + 1 })}
                  required
                  pattern="[a-z][a-z0-9_]{0,63}"
                  value={arm.key}
                  onChange={(e) =>
                    update({
                      ...plan,
                      arms: plan.arms.map((a, j) =>
                        j === i ? { ...a, key: e.target.value } : a,
                      ),
                    })
                  }
                />
                <Field
                  label={t("armName", { index: i + 1 })}
                  required
                  value={arm.name}
                  onChange={(e) =>
                    update({
                      ...plan,
                      arms: plan.arms.map((a, j) =>
                        j === i ? { ...a, name: e.target.value } : a,
                      ),
                    })
                  }
                />
                <Field
                  label={t("allocation", { index: i + 1 })}
                  type="number"
                  min={0.000001}
                  max={1}
                  step="any"
                  required
                  value={arm.allocation}
                  onChange={(e) =>
                    update({
                      ...plan,
                      arms: plan.arms.map((a, j) =>
                        j === i ? { ...a, allocation: e.target.valueAsNumber } : a,
                      ),
                    })
                  }
                />
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="control-arm"
                    checked={arm.is_control ?? false}
                    onChange={() =>
                      update({
                        ...plan,
                        arms: plan.arms.map((a, j) => ({ ...a, is_control: j === i })),
                      })
                    }
                  />
                  {t("controlArm", { index: i + 1 })}
                </label>
                <Button
                  type="button"
                  variant="outline"
                  disabled={plan.arms.length <= 2 || !!arm.is_control}
                  onClick={() =>
                    update({ ...plan, arms: plan.arms.filter((_, j) => j !== i) })
                  }
                >
                  {t("remove")}
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="outline"
              disabled={plan.arms.length >= 8}
              onClick={() =>
                update({
                  ...plan,
                  arms: [
                    ...plan.arms,
                    { key: "", name: "", is_control: false, allocation: 0.1 },
                  ],
                })
              }
            >
              {t("addArm")}
            </Button>
          </fieldset>
          <MetricFields
            title={t("primaryMetric")}
            metric={plan.primary_metric}
            onChange={(primary_metric) => update({ ...plan, primary_metric })}
          />
          {(["secondary_metrics", "guardrail_metrics"] as const).map((group) => (
            <div className="space-y-3" key={group}>
              {(plan[group] ?? []).map((metric, i) => (
                <div key={i} className="space-y-2">
                  <MetricFields
                    title={t(group) + ` ${i + 1}`}
                    guardrail={group === "guardrail_metrics"}
                    metric={metric}
                    onChange={(m) =>
                      update({
                        ...plan,
                        [group]: (plan[group] ?? []).map((v, j) => (i === j ? m : v)),
                      })
                    }
                  />
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() =>
                      update({
                        ...plan,
                        [group]: (plan[group] ?? []).filter((_, j) => j !== i),
                      })
                    }
                  >
                    {t("remove")}
                  </Button>
                </div>
              ))}
              <Button
                type="button"
                variant="outline"
                disabled={
                  1 +
                    (plan.secondary_metrics?.length ?? 0) +
                    (plan.guardrail_metrics?.length ?? 0) >=
                  16
                }
                onClick={() =>
                  update({
                    ...plan,
                    [group]: [
                      ...(plan[group] ?? []),
                      emptyMetric(group === "guardrail_metrics"),
                    ],
                  })
                }
              >
                {t("addMetric", { role: t(group) })}
              </Button>
            </div>
          ))}
          <div className="grid gap-4 sm:grid-cols-2">
            <Choice
              label={t("method")}
              value={plan.analysis_method}
              onChange={(v) => update({ ...plan, analysis_method: v })}
              options={METHODS.map((m) => [m, t(`methods.${m}`)])}
            />
            <Choice
              label={t("correction")}
              value={plan.multiple_comparison_strategy ?? "holm"}
              onChange={(v) => update({ ...plan, multiple_comparison_strategy: v })}
              options={[
                ["holm", t("holm")],
                ["bonferroni", t("bonferroni")],
                ["bh", t("bh")],
              ]}
            />
            <Choice
              label={t("sidedness")}
              value={plan.sidedness ?? "two-sided"}
              onChange={(v) => update({ ...plan, sidedness: v as Plan["sidedness"] })}
              options={[
                ["two-sided", t("twoSided")],
                ["greater", t("greater")],
                ["less", t("less")],
              ]}
            />
            <Field
              label={t("alpha")}
              type="number"
              required
              min={0.000001}
              max={0.2}
              step="any"
              value={plan.alpha ?? 0.05}
              onChange={(e) => update({ ...plan, alpha: e.target.valueAsNumber })}
            />
            <Field
              label={t("targetPower")}
              type="number"
              required
              min={0.5}
              max={0.999}
              step="any"
              value={plan.power ?? 0.8}
              onChange={(e) => update({ ...plan, power: e.target.valueAsNumber })}
            />
            <Choice
              label={t("mdeType")}
              value={plan.mde.type}
              onChange={(v) =>
                update({ ...plan, mde: { ...plan.mde, type: v as Plan["mde"]["type"] } })
              }
              options={[
                ["absolute", t("absolute")],
                ["relative", t("relative")],
              ]}
            />
            <Field
              label={t("mdeValue")}
              type="number"
              min={0.000001}
              step="any"
              required
              value={plan.mde.value}
              onChange={(e) =>
                update({ ...plan, mde: { ...plan.mde, value: e.target.valueAsNumber } })
              }
            />
            <Field
              label={t("baseline")}
              type="number"
              step="any"
              value={plan.baseline ?? ""}
              onChange={(e) =>
                update({
                  ...plan,
                  baseline: e.target.value === "" ? null : e.target.valueAsNumber,
                })
              }
            />
            <Field
              label={t("startDate")}
              type="date"
              value={plan.start_date ?? ""}
              onChange={(e) => update({ ...plan, start_date: e.target.value || null })}
            />
            <Field
              label={t("plannedDays")}
              type="number"
              min={1}
              step={1}
              value={plan.planned_duration_days ?? ""}
              onChange={(e) =>
                update({
                  ...plan,
                  planned_duration_days:
                    e.target.value === "" ? null : e.target.valueAsNumber,
                })
              }
            />
          </div>
          <p className="text-sm text-muted-foreground">{t("methodNote")}</p>
          {detail && (
            <Field
              label={t("changeReason")}
              required
              maxLength={2000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          )}
          <Button type="submit">{t(fork ? "saveVersion" : "saveDraft")}</Button>
        </fieldset>
      </form>
      {saved && !saved.locked_at && !archived && (
        <Button className="mt-4" disabled={busy || dirty} onClick={() => lock.mutate()}>
          {t("lockPlan")}
        </Button>
      )}
      {dirty && saved && (
        <p className="mt-2 text-sm text-muted-foreground">{t("saveBeforeLock")}</p>
      )}
      {invalid && (
        <p role="alert" className="text-danger">
          {t("invalidAllocation")}
        </p>
      )}
      {save.error && <ErrorState error={save.error} />}{" "}
      {lock.error && <ErrorState error={lock.error} />}
      {save.isSuccess && <p role="status">{t("saved")}</p>}
    </Panel>
  );
}

function PlanHistory({ id, current }: { id: string; current: number }) {
  const t = useTranslations("Workspace");
  const session = useSession();
  const [offset, setOffset] = useState(0);
  const [before, setBefore] = useState(1);
  const [after, setAfter] = useState(current);
  const history = useQuery({
    queryKey: ["plans", session.data?.user?.id, id, offset, current],
    queryFn: ({ signal }) =>
      apiGet("/experiments/{identifier}/plan-versions", {
        signal,
        params: { identifier: id },
        query: { limit: 20, offset },
      }),
  });
  const diff = useQuery({
    queryKey: ["planDiff", session.data?.user?.id, id, before, after],
    queryFn: ({ signal }) =>
      apiGet("/experiments/{identifier}/plan-versions/{before}/diff/{after}", {
        signal,
        params: { identifier: id, before: String(before), after: String(after) },
      }),
  });
  return (
    <Panel title={t("planHistory")}>
      {history.isPending ? (
        <LoadingState />
      ) : history.error ? (
        <ErrorState error={history.error} />
      ) : (
        <>
          <ul className="space-y-3">
            {history.data.plan_versions.map((v) => (
              <li key={v.id}>
                <details className="rounded border p-3">
                  <summary className="cursor-pointer">
                    {t("version", { version: v.version })}
                    {t("separator")}
                    {t(v.locked_at ? "locked" : "draft")}
                    {t("separator")}
                    {v.change_reason}
                  </summary>
                  <pre className="mt-2 overflow-auto text-xs">
                    {JSON.stringify(v.plan, null, 2)}
                  </pre>
                </details>
              </li>
            ))}
          </ul>
          <Pagination
            offset={offset}
            count={history.data.plan_versions.length}
            onChange={setOffset}
          />
        </>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field
          label={t("beforeVersion")}
          type="number"
          min={1}
          max={current}
          step={1}
          value={before}
          onChange={(e) => {
            if (e.target.valueAsNumber >= 1 && e.target.valueAsNumber <= current)
              setBefore(e.target.valueAsNumber);
          }}
        />
        <Field
          label={t("afterVersion")}
          type="number"
          min={1}
          max={current}
          step={1}
          value={after}
          onChange={(e) => {
            if (e.target.valueAsNumber >= 1 && e.target.valueAsNumber <= current)
              setAfter(e.target.valueAsNumber);
          }}
        />
      </div>
      {diff.isPending ? (
        <LoadingState />
      ) : diff.error ? (
        <ErrorState error={diff.error} />
      ) : (
        <pre className="overflow-auto text-xs" aria-label={t("planDiff")}>
          {JSON.stringify(diff.data.changes, null, 2)}
        </pre>
      )}
    </Panel>
  );
}

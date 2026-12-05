"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { apiWrite, type Schemas } from "@/lib/api/client";
import {
  defaultPower,
  designRequest,
  axisValues,
  type PowerInputs,
} from "@/lib/power-design";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { GlossaryHint } from "@/components/feedback/glossary-hint";
import { PowerCurve } from "@/components/charts/power-curve";
import { PlanningCurve } from "@/components/charts/planning-curve";
import { Choice, Field, PageHeading, Panel } from "./fields";

type CurveKind =
  | "power_vs_sample_size"
  | "power_vs_effect"
  | "sample_size_vs_mde"
  | "duration_vs_traffic";
export function PowerAnalysis() {
  const t = useTranslations("Workspace");
  const [input, setInput] = useState<PowerInputs>(defaultPower);
  const [treatments, setTreatments] = useState(1);
  const [correction, setCorrection] = useState<"bonferroni" | "holm">("bonferroni");
  const [heuristic, setHeuristic] = useState(false);
  const [total, setTotal] = useState(1000);
  const [traffic, setTraffic] = useState(100);
  const [exposure, setExposure] = useState(1);
  const [kind, setKind] = useState<CurveKind>("power_vs_sample_size");
  const [values, setValues] = useState("500,1000,5000,10000");
  const [invalid, setInvalid] = useState(false);
  const calculation = useMutation({
    mutationFn: async () => {
      const design = designRequest(input);
      const request =
        input.solve === "n" && treatments > 1
          ? { design, n_treatments: treatments, correction, sqrt_m_allocation: heuristic }
          : design;
      const data = await apiWrite<Schemas["Calculation"]>(
        input.solve === "n" && treatments > 1
          ? "/power/multi-arm"
          : input.metric === "binary"
            ? "/power/two-proportions"
            : "/power/two-means",
        "POST",
        request,
      );
      return { data, request };
    },
    onSuccess: ({ data }) => {
      if ("n_total" in data.result) setTotal(data.result.n_total);
    },
  });
  const duration = useMutation({
    mutationFn: async () => {
      const request: Schemas["Duration"] = {
        n_total: total,
        daily_eligible_traffic: traffic,
        exposure_fraction: exposure,
      };
      return {
        data: await apiWrite<Schemas["Calculation"]>("/power/duration", "POST", request),
        request,
      };
    },
  });
  const curve = useMutation({
    mutationFn: async () => {
      const axis = axisValues(values);
      let request: Schemas["DesignCurve"] | Schemas["DurationCurve"];
      if (kind === "duration_vs_traffic")
        request = {
          kind,
          design: {
            n_total: total,
            daily_eligible_traffic: traffic,
            exposure_fraction: exposure,
          },
          values: axis,
        };
      else {
        const design = designRequest(
          { ...input, cluster: false },
          kind === "sample_size_vs_mde" ? "n" : "power",
        );
        if (kind === "power_vs_sample_size") design.n_control = axis[0];
        else design.mde = { type: input.effectType, value: axis[0] };
        request = { kind, design, values: axis };
      }
      return {
        data: await apiWrite<Schemas["CurveCalculation"]>(
          "/power/curve",
          "POST",
          request,
        ),
        request,
      };
    },
  });
  function update<K extends keyof PowerInputs>(key: K, value: PowerInputs[K]) {
    setInput({ ...input, [key]: value });
    calculation.reset();
    curve.reset();
  }
  const number = (
    key: keyof PowerInputs,
    label: string,
    min: number,
    max?: number,
    step: number | "any" = "any",
  ) => (
    <Field
      key={key}
      label={label}
      type="number"
      required
      min={min}
      max={max}
      step={step}
      value={Number.isFinite(Number(input[key])) ? Number(input[key]) : ""}
      onChange={(e) => update(key, e.target.valueAsNumber as never)}
    />
  );
  const busy = calculation.isPending || curve.isPending || duration.isPending;
  const effectAxis = t(
    input.effectType === "relative"
      ? "relativeEffectAxis"
      : input.metric === "binary"
        ? "binaryEffectAxis"
        : "continuousEffectAxis",
  );
  const curveWarnings = [
    ...new Set(
      curve.data?.data.calculations.flatMap((c) => c.result.warnings ?? []) ?? [],
    ),
  ];
  return (
    <div className="space-y-6">
      <PageHeading title={t("powerTitle")} description={t("powerDescription")} />
      <p className="rounded-lg border border-info/30 bg-info-subtle p-4 text-sm text-info">
        {t("prospectiveNote")}
      </p>
      <Panel title={t("designAssumptions")}>
        <p className="text-sm text-muted-foreground">{t("unitsNote")}</p>
        <p className="text-sm text-muted-foreground">{t("sdNote")}</p>
        <div className="flex gap-3">
          <GlossaryHint term="power" />
          <GlossaryHint term="mde" />
        </div>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            duration.reset();
            curve.reset();
            calculation.mutate();
          }}
        >
          <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2">
            <Choice
              label={t("metricType")}
              value={input.metric}
              onChange={(v) => update("metric", v as PowerInputs["metric"])}
              options={[
                ["binary", t("binary")],
                ["continuous", t("continuous")],
              ]}
            />
            <Choice
              label={t("solveFor")}
              value={input.solve}
              onChange={(v) => update("solve", v as PowerInputs["solve"])}
              options={[
                ["n", t("sampleSize")],
                ["power", t("targetPower")],
                ["mde", t("detectableEffect")],
              ]}
            />
            {number(
              "baseline",
              t("baseline"),
              input.metric === "binary" ? 0.000001 : 0,
              input.metric === "binary" ? 0.999999 : undefined,
            )}
            {input.metric === "continuous" && (
              <>
                {number("sd", t("sdControl"), 0.000001)}
                {number("sdTreatment", t("sdTreatment"), 0.000001)}
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={input.equalVariances}
                    onChange={(e) => update("equalVariances", e.target.checked)}
                  />
                  {t("equalVariances")}
                </label>
              </>
            )}
            <Choice
              label={t("mdeType")}
              value={input.effectType}
              onChange={(v) => update("effectType", v as PowerInputs["effectType"])}
              options={[
                ["absolute", t("absolute")],
                ["relative", t("relative")],
              ]}
            />
            {number("effect", t("mdeValue"), 0.000001)}
            {number("n", t("plannedControl"), 2, 10000000, 1)}
            {number("power", t("targetPower"), 0.5, 0.999)}
            {number("alpha", t("alpha"), 0.000001, 0.2)}
            {number("ratio", t("allocationRatio"), 0.05, 20)}
            <Choice
              label={t("direction")}
              value={input.direction}
              onChange={(v) => update("direction", v as PowerInputs["direction"])}
              options={[
                ["increase", t("increase")],
                ["decrease", t("decrease")],
              ]}
            />
            <Choice
              label={t("sidedness")}
              value={input.sidedness}
              onChange={(v) => update("sidedness", v as PowerInputs["sidedness"])}
              options={[
                ["two-sided", t("twoSided")],
                ["greater", t("greater")],
                ["less", t("less")],
              ]}
            />
            {input.solve === "n" && (
              <>
                <Field
                  label={t("treatmentCount")}
                  type="number"
                  required
                  min={1}
                  max={32}
                  step={1}
                  value={treatments}
                  onChange={(e) => {
                    setTreatments(e.target.valueAsNumber);
                    calculation.reset();
                  }}
                />
                {treatments > 1 && (
                  <>
                    <Choice
                      label={t("correction")}
                      value={correction}
                      onChange={(v) => {
                        setCorrection(v as typeof correction);
                        calculation.reset();
                      }}
                      options={[
                        ["bonferroni", t("bonferroni")],
                        ["holm", t("holm")],
                      ]}
                    />
                    <label className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={heuristic}
                        onChange={(e) => {
                          setHeuristic(e.target.checked);
                          calculation.reset();
                        }}
                      />
                      {t("allocationHeuristic")}
                    </label>
                  </>
                )}
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={input.cluster}
                    onChange={(e) => update("cluster", e.target.checked)}
                  />
                  {t("clusterPlanning")}
                </label>
                {input.cluster && (
                  <>
                    {number("clusterSize", t("meanClusterSize"), 1, 1000000)}
                    {number("icc", t("icc"), 0, 1)}
                    {number("cv", t("cvClusterSize"), 0, 5)}
                  </>
                )}
              </>
            )}
            <p className="text-sm text-muted-foreground sm:col-span-2">
              {t("knownInputsNote")}
            </p>
            <Button type="submit">{t("calculate")}</Button>
          </fieldset>
        </form>
        {calculation.error && <ErrorState error={calculation.error} />}
      </Panel>
      {calculation.data && (
        <CalculationResult
          value={calculation.data.data}
          request={calculation.data.request}
        />
      )}
      <Panel title={t("durationTitle")}>
        <p className="text-sm text-muted-foreground">{t("durationNote")}</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            duration.mutate();
          }}
        >
          <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-3">
            <Field
              label={t("totalUnits")}
              type="number"
              min={1}
              max={100000000}
              step={1}
              required
              value={total}
              onChange={(e) => {
                setTotal(e.target.valueAsNumber);
                duration.reset();
                curve.reset();
              }}
            />
            <Field
              label={t("dailyTraffic")}
              type="number"
              min={0.000001}
              step="any"
              required
              value={traffic}
              onChange={(e) => {
                setTraffic(e.target.valueAsNumber);
                duration.reset();
                curve.reset();
              }}
            />
            <Field
              label={t("exposure")}
              type="number"
              min={0.000001}
              max={1}
              step="any"
              required
              value={exposure}
              onChange={(e) => {
                setExposure(e.target.valueAsNumber);
                duration.reset();
                curve.reset();
              }}
            />
            <Button type="submit">{t("calculateDuration")}</Button>
          </fieldset>
        </form>
        {duration.error && <ErrorState error={duration.error} />}
      </Panel>
      {duration.data && (
        <CalculationResult value={duration.data.data} request={duration.data.request} />
      )}
      <Panel title={t("sensitivity")}>
        <p className="text-sm text-muted-foreground">{t("curveNote")}</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            try {
              axisValues(values);
              setInvalid(false);
              curve.mutate();
            } catch {
              setInvalid(true);
            }
          }}
        >
          <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2">
            <Choice
              label={t("curveKind")}
              value={kind}
              onChange={(v) => {
                setKind(v as CurveKind);
                setValues(
                  v === "power_vs_sample_size"
                    ? "500,1000,5000,10000"
                    : v === "duration_vs_traffic"
                      ? "100,500,1000"
                      : "0.005,0.01,0.02",
                );
                curve.reset();
              }}
              options={[
                ["power_vs_sample_size", t("curveSamplePower")],
                ["power_vs_effect", t("curveEffectPower")],
                ["sample_size_vs_mde", t("curveEffectSize")],
                ["duration_vs_traffic", t("curveTraffic")],
              ]}
            />
            <Field
              label={t("axisValues")}
              required
              value={values}
              onChange={(e) => {
                setValues(e.target.value);
                curve.reset();
              }}
            />
            <Button type="submit">{t("calculateCurve")}</Button>
          </fieldset>
        </form>
        {invalid && (
          <p role="alert" className="text-danger">
            {t("invalidAxis")}
          </p>
        )}
        {curve.error && <ErrorState error={curve.error} />}
      </Panel>
      {curve.data && (
        <Panel title={t("curveResult")}>
          {!!curveWarnings.length && (
            <div role="status" className="rounded bg-warning-subtle p-3 text-warning">
              <h3>{t("warnings")}</h3>
              <ul lang="en" className="list-inside list-disc">
                {curveWarnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}
          <details>
            <summary>{t("submittedInputs")}</summary>
            <pre className="overflow-auto text-xs">
              {JSON.stringify(curve.data.request, null, 2)}
            </pre>
          </details>
          {curve.data.data.curve.y_name === "power" ? (
            <PowerCurve
              title={t("sensitivity")}
              points={curve.data.data.curve.points}
              xAxis={
                curve.data.request.kind === "power_vs_sample_size"
                  ? t("plannedControl")
                  : effectAxis
              }
              xSignificantDigits={
                curve.data.request.kind === "power_vs_sample_size" ? undefined : 6
              }
              targetPower={input.power}
            />
          ) : (
            <PlanningCurve
              points={curve.data.data.curve.points}
              xLabel={
                curve.data.request.kind === "duration_vs_traffic"
                  ? t("dailyTraffic")
                  : effectAxis
              }
              yLabel={t(curve.data.data.curve.y_name === "days" ? "days" : "totalUnits")}
            />
          )}
          {curve.data.data.calculations.map((c, i) => (
            <details key={i} className="rounded border p-3">
              <summary>{t("point", { index: i + 1 })}</summary>
              <CalculationResult value={c} />
            </details>
          ))}
        </Panel>
      )}
    </div>
  );
}

export function CalculationResult({
  value,
  request,
}: {
  value: Schemas["Calculation"];
  request?: unknown;
}) {
  const t = useTranslations("Workspace");
  const locale = useLocale();
  const format = new Intl.NumberFormat(locale, { maximumSignificantDigits: 9 });
  const result = value.result;
  const fields = [
    "n_control",
    "n_treatment",
    "n_total",
    "power",
    "mde_absolute",
    "mde_relative",
    "alpha_per_comparison",
    "design_effect",
    "clusters_control",
    "clusters_treatment",
    "days",
    "weeks_rounded_days",
  ] as const;
  return (
    <Panel title={t("calculationResult")}>
      <p className="text-sm">{t("engineVersion", { version: value.engine_version })}</p>
      <dl className="grid gap-3 sm:grid-cols-2">
        {fields.map((key) => {
          const number = (result as Record<string, unknown>)[key];
          return typeof number === "number" ? (
            <div key={key}>
              <dt className="text-sm text-muted-foreground">
                {t(`resultFields.${key}`)}
              </dt>
              <dd className="tabular text-lg font-medium">{format.format(number)}</dd>
            </div>
          ) : null;
        })}
      </dl>
      {"method" in result && (
        <p className="break-all font-mono text-xs">{result.method}</p>
      )}
      {"assumptions" in result && (
        <div>
          <h3 className="font-medium">{t("assumptions")}</h3>
          <ul lang="en" className="list-inside list-disc text-sm">
            {result.assumptions.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>
      )}
      {!!result.warnings?.length && (
        <div role="status" className="rounded bg-warning-subtle p-3 text-warning">
          <h3 className="font-medium">{t("warnings")}</h3>
          <ul lang="en" className="list-inside list-disc text-sm">
            {result.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      {request !== undefined && (
        <details>
          <summary className="cursor-pointer">{t("submittedInputs")}</summary>
          <pre className="overflow-auto text-xs">{JSON.stringify(request, null, 2)}</pre>
        </details>
      )}
    </Panel>
  );
}

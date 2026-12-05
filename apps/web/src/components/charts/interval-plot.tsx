"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo, type ReactNode } from "react";

import { EmptyState } from "@/components/feedback/empty-state";

import { ChartFrame, DataTable } from "./chart-frame";
import { EChart } from "./echart";
import { createFormatter, type ValueFormat } from "./format";
import { intervalOption, type IntervalRow } from "./options/interval";
import type { ChartTheme } from "./theme";

export interface IntervalPlotRow extends Omit<IntervalRow, "estimate"> {
  /** null when the engine reported the estimate as not estimable. */
  estimate: number | null;
}

/**
 * Confidence-interval plot (one row) or forest plot (several rows). Values come
 * from the API's AnalysisResult; nothing is computed here.
 */
export function IntervalPlot({
  title,
  description,
  axis,
  rows,
  level,
  format = "percentagePoints",
  nullValue = 0,
  mde = null,
  pointwise = rows.length > 1,
  valueSignificantDigits,
}: {
  title: string;
  description?: ReactNode;
  /** Axis title without unit; the unit follows from `format`. */
  axis: string;
  rows: readonly IntervalPlotRow[];
  /** Confidence level in (0, 1), e.g. 0.95. */
  level: number;
  format?: ValueFormat;
  nullValue?: number;
  mde?: number | null;
  /** Show the pointwise-coverage note (default for several comparisons). */
  pointwise?: boolean;
  valueSignificantDigits?: number;
}) {
  const t = useTranslations("Charts");
  const locale = useLocale();
  const fmt = useMemo(
    () => createFormatter(locale, format, { significantDigits: valueSignificantDigits }),
    [locale, format, valueSignificantDigits],
  );
  const levelPct = Math.round(level * 1000) / 10;
  const plotted = useMemo(
    () => rows.filter((r): r is IntervalRow => r.estimate !== null),
    [rows],
  );
  const intervalLabel = t("interval.interval", { level: levelPct });
  const labels = useMemo(
    () => ({
      noDifference: t("interval.noDifference"),
      mde: t("interval.mde"),
      estimate: t("interval.estimate"),
      interval: intervalLabel,
    }),
    [t, intervalLabel],
  );
  const build = useCallback(
    (theme: ChartTheme) =>
      intervalOption({ rows: plotted, theme, fmt, axis, nullValue, mde, labels }),
    [plotted, fmt, axis, nullValue, mde, labels],
  );

  const bound = (v: number | null) =>
    v === null ? t("interval.unbounded") : fmt.value(v, { signed: true });
  const table = (
    <DataTable
      columns={[
        t("interval.comparison"),
        t("interval.estimate"),
        t("interval.lower"),
        t("interval.upper"),
      ]}
      rows={rows.map((r) =>
        r.estimate === null
          ? [r.label, t("interval.notEstimable"), "—", "—"]
          : [
              r.label,
              fmt.value(r.estimate, { signed: true }),
              bound(r.lower),
              bound(r.upper),
            ],
      )}
    />
  );

  return (
    <ChartFrame
      title={title}
      description={description}
      table={table}
      notes={pointwise ? <p>{t("interval.pointwise")}</p> : undefined}
    >
      {plotted.length === 0 ? (
        <EmptyState title={t("noData")} />
      ) : (
        <EChart
          build={build}
          height={Math.max(140, 72 + plotted.length * 56)}
          label={t("interval.summary", {
            count: plotted.length,
            level: levelPct,
            axis: fmt.unit ? `${axis} (${fmt.unit})` : axis,
          })}
        />
      )}
    </ChartFrame>
  );
}

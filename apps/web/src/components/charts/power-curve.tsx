"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo, type ReactNode } from "react";

import { ChartFrame, DataTable } from "./chart-frame";
import { EChart } from "./echart";
import { createFormatter, type ValueFormat } from "./format";
import { powerCurveOption } from "./options/power-curve";
import type { ChartTheme } from "./theme";

/** Prospective power curve from the API's CurveResult points. */
export function PowerCurve({
  title,
  description,
  points,
  xAxis,
  xFormat = "number",
  xDigits = 0,
  xSignificantDigits,
  targetPower = null,
  designX = null,
}: {
  title: string;
  description?: ReactNode;
  points: readonly { x: number; y: number }[];
  xAxis: string;
  xFormat?: ValueFormat;
  xDigits?: number;
  xSignificantDigits?: number;
  targetPower?: number | null;
  designX?: number | null;
}) {
  const t = useTranslations("Charts.power");
  const locale = useLocale();
  const xFmt = useMemo(
    () =>
      createFormatter(locale, xFormat, {
        digits: xDigits,
        significantDigits: xSignificantDigits,
      }),
    [locale, xFormat, xDigits, xSignificantDigits],
  );
  const powerFmt = useMemo(
    () => createFormatter(locale, "percent", { digits: 0 }),
    [locale],
  );
  const tableFmt = useMemo(
    () => createFormatter(locale, "percent", { digits: 1 }),
    [locale],
  );
  const labels = useMemo(
    () => ({ target: t("target"), design: t("design"), power: t("power") }),
    [t],
  );
  const build = useCallback(
    (theme: ChartTheme) =>
      powerCurveOption({
        points,
        theme,
        xFmt,
        powerFmt,
        xAxis,
        powerAxis: labels.power,
        targetPower,
        designX,
        labels,
      }),
    [points, xFmt, powerFmt, xAxis, targetPower, designX, labels],
  );
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);

  return (
    <ChartFrame
      title={title}
      description={description}
      notes={<p>{t("prospective")}</p>}
      table={
        <DataTable
          columns={[xFmt.unit ? `${xAxis} (${xFmt.unit})` : xAxis, t("power")]}
          rows={points.map((p) => [xFmt.value(p.x), tableFmt.value(p.y)])}
        />
      }
    >
      <EChart
        build={build}
        height={300}
        label={t("summary", {
          count: points.length,
          axis: xAxis,
          minX: xFmt.value(Math.min(...xs)),
          maxX: xFmt.value(Math.max(...xs)),
          minY: tableFmt.value(Math.min(...ys)),
          maxY: tableFmt.value(Math.max(...ys)),
        })}
      />
    </ChartFrame>
  );
}

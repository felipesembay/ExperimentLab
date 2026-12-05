"use client";
import { useCallback, useMemo } from "react";
import { useLocale, useTranslations } from "next-intl";
import { ChartFrame, DataTable } from "./chart-frame";
import { EChart } from "./echart";
import type { ChartTheme } from "./theme";
import { createFormatter } from "./format";
import { baseOption, gridBox, valueAxisStyle } from "./options/common";
export function PlanningCurve({
  points,
  xLabel,
  yLabel,
}: {
  points: readonly { x: number; y: number }[];
  xLabel: string;
  yLabel: string;
}) {
  const locale = useLocale();
  const t = useTranslations("Workspace");
  const fmt = useMemo(
    () => createFormatter(locale, "number", { significantDigits: 6 }),
    [locale],
  );
  const count = useMemo(() => createFormatter(locale, "number", { digits: 0 }), [locale]);
  const build = useCallback(
    (theme: ChartTheme) => ({
      ...baseOption(theme),
      grid: gridBox({ top: 30, right: 30, bottom: 10, left: 10 }),
      xAxis: {
        type: "value" as const,
        name: xLabel,
        nameLocation: "middle" as const,
        nameGap: 30,
        ...valueAxisStyle(theme),
      },
      yAxis: {
        type: "value" as const,
        min: 0,
        name: yLabel,
        nameLocation: "middle" as const,
        nameGap: 45,
        ...valueAxisStyle(theme),
      },
      series: [
        {
          type: "line" as const,
          data: points.map((p) => [p.x, p.y]),
          lineStyle: { color: theme.series[0] },
          itemStyle: { color: theme.series[0] },
        },
      ],
    }),
    [points, xLabel, yLabel],
  );
  return (
    <ChartFrame
      title={t("sensitivity")}
      table={
        <DataTable
          columns={[xLabel, yLabel]}
          rows={points.map((p) => [fmt.value(p.x), count.value(p.y)])}
        />
      }
      notes={<p>{t("prospectiveNote")}</p>}
    >
      <EChart
        build={build}
        height={300}
        label={t("planningSummary", { x: xLabel, y: yLabel })}
      />
    </ChartFrame>
  );
}

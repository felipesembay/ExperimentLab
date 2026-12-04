import type { ChartTheme } from "../theme";
import { baseOption } from "./common";

export interface QualityCounts {
  pass: number;
  fail: number;
  skipped: number;
}

/** One stacked bar of check outcomes; counts are labelled, so colour is redundant. */
export function qualitySummaryOption(input: {
  counts: QualityCounts;
  theme: ChartTheme;
  labels: Record<keyof QualityCounts, string>;
}) {
  const { counts, theme, labels } = input;
  const total = counts.pass + counts.fail + counts.skipped;
  const keys = ["pass", "fail", "skipped"] as const;
  const colors = { pass: theme.success, fail: theme.danger, skipped: theme.neutral };
  return {
    ...baseOption(theme),
    grid: { left: 0, right: 0, top: 28, bottom: 0, containLabel: false },
    legend: {
      top: 0,
      left: 0,
      textStyle: { color: theme.text },
      itemWidth: 12,
      itemHeight: 12,
      data: keys.map((k) => labels[k]),
    },
    xAxis: { type: "value" as const, min: 0, max: Math.max(total, 1), show: false },
    yAxis: { type: "category" as const, data: [""], show: false },
    series: keys.map((k) => ({
      id: k,
      type: "bar" as const,
      name: labels[k],
      stack: "checks",
      barWidth: 20,
      itemStyle: { color: colors[k], borderColor: theme.surface, borderWidth: 1 },
      label: {
        show: counts[k] > 0,
        position: "inside" as const,
        color: theme.surface,
        fontWeight: "bold" as const,
      },
      data: [counts[k]],
    })),
  };
}

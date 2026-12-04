import type { ChartFormatter } from "../format";
import type { ChartTheme } from "../theme";
import { axisTitle, baseOption, gridBox, tooltipText, valueAxisStyle } from "./common";

export interface VariantRate {
  key: string;
  label: string;
  /** Observed rate in [0, 1] (successes / n). */
  rate: number;
  n: number;
  /** Interval supplied by the engine/API; never computed in the browser. */
  lower?: number | null;
  upper?: number | null;
}

export interface RateByVariantInput {
  variants: readonly VariantRate[];
  theme: ChartTheme;
  fmt: ChartFormatter;
  axis: string;
  labels: { rate: string; interval: string };
}

/**
 * Conversion (or any rate) by variant. Bars encode magnitude by length, so the
 * rate axis always starts at 0 (a truncated axis would exaggerate differences).
 * Arms share one colour: the category axis, not colour, identifies them.
 */
export function rateByVariantOption(input: RateByVariantInput) {
  const { variants, theme, fmt, labels } = input;
  if (variants.length === 0) throw new Error("Rate charts need at least one variant");
  for (const v of variants) {
    if (!(v.rate >= 0 && v.rate <= 1)) throw new Error("Rates must lie in [0, 1]");
  }
  const hasIntervals = variants.some((v) => v.lower != null && v.upper != null);
  return {
    ...baseOption(theme),
    grid: gridBox({ top: 24, right: 16, bottom: 8, left: 8 }),
    tooltip: {
      confine: true,
      trigger: "item" as const,
      formatter: (p: { dataIndex: number }) => {
        const v = variants[p.dataIndex];
        if (!v) return "";
        const ci =
          v.lower != null && v.upper != null
            ? `<br/>${tooltipText(labels.interval)}: [${tooltipText(fmt.value(v.lower))}, ${tooltipText(fmt.value(v.upper))}]`
            : "";
        return `${tooltipText(v.label)} (n = ${v.n})<br/>${tooltipText(labels.rate)}: ${tooltipText(fmt.value(v.rate))}${ci}`;
      },
    },
    xAxis: {
      type: "category" as const,
      data: variants.map((v) => v.label),
      axisLine: { lineStyle: { color: theme.axis } },
      axisTick: { show: false },
      axisLabel: { color: theme.text },
    },
    yAxis: {
      type: "value" as const,
      // Zero-based; the top is a round value chosen by ECharts from the bars and
      // interval series, so upper bounds are never cut off.
      min: 0,
      name: axisTitle(input.axis, fmt.unit),
      nameLocation: "middle" as const,
      nameGap: 48,
      ...valueAxisStyle(theme),
      axisLabel: { color: theme.muted, formatter: (v: number) => fmt.value(v) },
    },
    series: [
      {
        id: "rate",
        type: "bar" as const,
        name: labels.rate,
        barMaxWidth: 56,
        itemStyle: { color: theme.series[0], borderRadius: [3, 3, 0, 0] },
        data: variants.map((v) => v.rate),
      },
      ...(hasIntervals
        ? [
            {
              id: "interval",
              type: "custom" as const,
              silent: true,
              data: variants
                .map((v, i) => [i, v.lower ?? null, v.upper ?? null])
                .filter((d) => d[1] !== null && d[2] !== null),
              encode: { x: 0, y: [1, 2] },
              renderItem: (
                _params: unknown,
                api: {
                  value: (d: number) => number;
                  coord: (v: [number, number]) => [number, number];
                  size: (v: [number, number]) => [number, number];
                },
              ) => {
                const cat = api.value(0);
                const lo = api.coord([cat, api.value(1)]);
                const hi = api.coord([cat, api.value(2)]);
                const cap = Math.max(4, api.size([1, 0])[0] * 0.12);
                const style = { stroke: theme.text, lineWidth: 1.5 };
                return {
                  type: "group",
                  children: [
                    {
                      type: "line",
                      shape: { x1: lo[0], y1: lo[1], x2: hi[0], y2: hi[1] },
                      style,
                    },
                    {
                      type: "line",
                      shape: { x1: lo[0] - cap, y1: lo[1], x2: lo[0] + cap, y2: lo[1] },
                      style,
                    },
                    {
                      type: "line",
                      shape: { x1: hi[0] - cap, y1: hi[1], x2: hi[0] + cap, y2: hi[1] },
                      style,
                    },
                  ],
                };
              },
              z: 3,
            },
          ]
        : []),
    ],
  };
}

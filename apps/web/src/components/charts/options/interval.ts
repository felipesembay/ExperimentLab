import type { ChartFormatter } from "../format";
import type { ChartTheme } from "../theme";
import {
  axisTitle,
  baseOption,
  gridBox,
  tooltipText,
  paddedExtent,
  valueAxisStyle,
} from "./common";

/** One estimate with its interval (bounds may be unbounded, e.g. one-sided tests). */
export interface IntervalRow {
  key: string;
  label: string;
  estimate: number;
  lower: number | null;
  upper: number | null;
}

export interface IntervalChartInput {
  rows: readonly IntervalRow[];
  theme: ChartTheme;
  fmt: ChartFormatter;
  axis: string;
  /** Effect value meaning "no difference" (0 for differences, 1 for ratios). */
  nullValue?: number;
  /** Planned MDE magnitude: drawn at nullValue ± mde when provided. */
  mde?: number | null;
  labels: { noDifference: string; mde: string; estimate: string; interval: string };
}

/**
 * CI plot (one row) and forest plot (many rows): point estimate + interval
 * whiskers on a value axis that always contains the null value, every finite
 * interval bound and the MDE lines, so no interval is truncated.
 */
export function intervalOption(input: IntervalChartInput) {
  const { rows, theme, fmt, labels } = input;
  if (rows.length === 0) throw new Error("Interval charts need at least one estimate");
  const nullValue = input.nullValue ?? 0;
  const mde = input.mde ?? null;
  const [min, max] = paddedExtent([
    nullValue,
    ...rows.flatMap((r) => [r.estimate, r.lower ?? NaN, r.upper ?? NaN]),
    ...(mde !== null ? [nullValue - mde, nullValue + mde] : []),
  ]);
  const color = theme.series[0];

  const markLines = [
    {
      xAxis: nullValue,
      name: labels.noDifference,
      lineStyle: { color: theme.text, type: "solid" as const, width: 1 },
      // Category axis is inverted: "start" places the label at the top.
      label: {
        formatter: labels.noDifference,
        color: theme.text,
        position: "start" as const,
      },
    },
    ...(mde !== null
      ? [nullValue - mde, nullValue + mde].map((x) => ({
          xAxis: x,
          name: labels.mde,
          lineStyle: { color: theme.muted, type: "dashed" as const, width: 1 },
          label: {
            formatter: labels.mde,
            color: theme.muted,
            position: "start" as const,
          },
        }))
      : []),
  ];

  return {
    ...baseOption(theme),
    grid: gridBox({ top: 28, right: 24, bottom: 8, left: 8 }),
    tooltip: {
      confine: true,
      trigger: "item" as const,
      formatter: (p: { dataIndex: number }) => {
        const r = rows[p.dataIndex];
        if (!r) return "";
        const lo = r.lower === null ? "−∞" : fmt.value(r.lower, { signed: true });
        const hi = r.upper === null ? "+∞" : fmt.value(r.upper, { signed: true });
        return `${tooltipText(r.label)}<br/>${tooltipText(labels.estimate)}: ${tooltipText(fmt.value(r.estimate, { signed: true }))}<br/>${tooltipText(labels.interval)}: [${tooltipText(lo)}, ${tooltipText(hi)}]`;
      },
    },
    xAxis: {
      type: "value" as const,
      min,
      max,
      scale: true,
      name: axisTitle(input.axis, fmt.unit),
      nameLocation: "middle" as const,
      nameGap: 30,
      ...valueAxisStyle(theme),
      axisLabel: {
        color: theme.muted,
        // Padded extents are not round numbers: hide their edge labels.
        showMinLabel: false,
        showMaxLabel: false,
        formatter: (v: number) => fmt.value(v, { signed: true }),
      },
    },
    yAxis: {
      type: "category" as const,
      inverse: true,
      data: rows.map((r) => r.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: theme.text },
    },
    series: [
      {
        id: "interval",
        type: "custom" as const,
        silent: true,
        // [category, lower (or axis edge), upper (or axis edge), lower open, upper open]
        data: rows.map((r, i) => [
          i,
          r.lower ?? min,
          r.upper ?? max,
          r.lower === null ? 1 : 0,
          r.upper === null ? 1 : 0,
        ]),
        encode: { x: [1, 2], y: 0 },
        renderItem: (
          _params: unknown,
          api: {
            value: (d: number) => number;
            coord: (v: [number, number]) => [number, number];
            size: (v: [number, number]) => [number, number];
          },
        ) => {
          const cat = api.value(0);
          const lo = api.coord([api.value(1), cat]);
          const hi = api.coord([api.value(2), cat]);
          const cap = Math.max(4, api.size([0, 1])[1] * 0.18);
          const style = { stroke: color, lineWidth: 2 };
          const capLine = (x: number) => ({
            type: "line",
            shape: { x1: x, y1: lo[1] - cap, x2: x, y2: lo[1] + cap },
            style,
          });
          // An unbounded side (one-sided interval) runs to the axis edge without a
          // cap, so it is not mistaken for a finite limit.
          return {
            type: "group",
            children: [
              {
                type: "line",
                shape: { x1: lo[0], y1: lo[1], x2: hi[0], y2: hi[1] },
                style,
              },
              ...(api.value(3) ? [] : [capLine(lo[0])]),
              ...(api.value(4) ? [] : [capLine(hi[0])]),
            ],
          };
        },
        markLine: { symbol: "none", silent: true, data: markLines },
      },
      {
        id: "estimate",
        type: "scatter" as const,
        name: labels.estimate,
        symbol: "circle",
        symbolSize: 10,
        itemStyle: { color, borderColor: theme.surface, borderWidth: 1.5 },
        data: rows.map((r, i) => [r.estimate, i]),
        z: 3,
      },
    ],
  };
}

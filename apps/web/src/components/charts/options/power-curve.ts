import type { ChartFormatter } from "../format";
import type { ChartTheme } from "../theme";
import { axisTitle, baseOption, gridBox, valueAxisStyle } from "./common";

export interface PowerCurveInput {
  /** Curve points from the API (`CurveResult.points`): y is power in [0, 1]. */
  points: readonly { x: number; y: number }[];
  theme: ChartTheme;
  xFmt: ChartFormatter;
  powerFmt: ChartFormatter;
  xAxis: string;
  powerAxis: string;
  /** Planned power target, e.g. 0.8 (horizontal reference). */
  targetPower?: number | null;
  /** Design value on the x axis, e.g. planned sample size (vertical reference). */
  designX?: number | null;
  labels: { target: string; design: string; power: string };
}

/** Prospective power curve. The power axis is fixed to [0, 1]: never rescaled. */
export function powerCurveOption(input: PowerCurveInput) {
  const { theme, labels } = input;
  if (input.points.length < 2) throw new Error("A power curve needs at least two points");
  for (const p of input.points) {
    if (!(p.y >= 0 && p.y <= 1)) throw new Error("Power values must lie in [0, 1]");
  }
  const marks = [
    ...(input.targetPower != null
      ? [
          {
            yAxis: input.targetPower,
            name: labels.target,
            lineStyle: { color: theme.muted, type: "dashed" as const },
            label: {
              formatter: labels.target,
              color: theme.muted,
              position: "insideEndTop" as const,
            },
          },
        ]
      : []),
    ...(input.designX != null
      ? [
          {
            xAxis: input.designX,
            name: labels.design,
            lineStyle: { color: theme.series[1], type: "dashed" as const },
            label: {
              formatter: labels.design,
              color: theme.text,
              position: "end" as const,
            },
          },
        ]
      : []),
  ];
  return {
    ...baseOption(theme),
    grid: gridBox({ top: 28, right: 32, bottom: 8, left: 8 }),
    tooltip: {
      confine: true,
      trigger: "axis" as const,
      valueFormatter: (v: number) => input.powerFmt.value(v),
    },
    xAxis: {
      type: "value" as const,
      scale: true,
      name: axisTitle(input.xAxis, input.xFmt.unit),
      nameLocation: "middle" as const,
      nameGap: 30,
      ...valueAxisStyle(theme),
      axisLabel: { color: theme.muted, formatter: (v: number) => input.xFmt.value(v) },
    },
    yAxis: {
      type: "value" as const,
      min: 0,
      max: 1,
      interval: 0.2,
      name: axisTitle(input.powerAxis, input.powerFmt.unit),
      nameLocation: "middle" as const,
      nameGap: 48,
      ...valueAxisStyle(theme),
      axisLabel: {
        color: theme.muted,
        formatter: (v: number) => input.powerFmt.value(v),
      },
    },
    series: [
      {
        id: "power",
        type: "line" as const,
        name: labels.power,
        showSymbol: false,
        lineStyle: { color: theme.series[0], width: 2.5 },
        itemStyle: { color: theme.series[0] },
        data: input.points.map((p) => [p.x, p.y]),
        markLine: { symbol: "none", silent: true, data: marks },
      },
    ],
  };
}

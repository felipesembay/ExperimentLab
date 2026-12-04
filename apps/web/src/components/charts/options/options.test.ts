// @vitest-environment node
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { parseThemeTokens } from "@/lib/design/tokens";

import { echarts, type ChartOption } from "../echarts";
import { createFormatter } from "../format";
import { chartThemeFrom, type ChartTheme } from "../theme";
import { intervalOption } from "./interval";
import { powerCurveOption } from "./power-curve";
import { qualitySummaryOption } from "./quality-summary";
import { rateByVariantOption } from "./rate-by-variant";

const css = readFileSync(
  fileURLToPath(new URL("../../../app/globals.css", import.meta.url)),
  "utf8",
);
const tokens = parseThemeTokens(css);
const THEMES: Record<"light" | "dark", ChartTheme> = {
  light: chartThemeFrom((t) => tokens.light.get(t)),
  dark: chartThemeFrom((t) => tokens.dark.get(t)),
};
const light = THEMES.light;
const pp = createFormatter("en", "percentagePoints");
const pct = createFormatter("en", "percent", { digits: 1 });
const count = createFormatter("en", "number", { digits: 0 });
const power = createFormatter("en", "percent", { digits: 0 });

// Synthetic illustration values (not results from any dataset).
const ROWS = [
  { key: "a", label: "Treatment A", estimate: 0.012, lower: 0.0028, upper: 0.0212 },
  { key: "b", label: "Treatment B", estimate: -0.004, lower: -0.013, upper: 0.005 },
  { key: "c", label: "Treatment C", estimate: 0.006, lower: -0.001, upper: null },
] as const;
const intervalLabels = {
  noDifference: "No difference",
  mde: "MDE",
  estimate: "Estimate",
  interval: "95% CI",
};
const POWER_POINTS = Array.from({ length: 21 }, (_, i) => {
  const n = 1000 + i * 1000;
  return { x: n, y: 1 - Math.exp(-n / 9000) };
});
const VARIANTS = [
  {
    key: "control",
    label: "Control",
    rate: 0.12,
    n: 10000,
    lower: 0.1137,
    upper: 0.1265,
  },
  {
    key: "treatment",
    label: "Treatment",
    rate: 0.132,
    n: 10000,
    lower: 0.1254,
    upper: 0.1388,
  },
];

type AnyOption = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

describe("interval (CI / forest) charts", () => {
  const opt = intervalOption({
    rows: ROWS,
    theme: light,
    fmt: pp,
    axis: "Difference in conversion",
    mde: 0.01,
    labels: intervalLabels,
  }) as AnyOption;

  it("never truncates an interval and always shows the null value and MDE", () => {
    const { min, max } = opt.xAxis;
    for (const r of ROWS) {
      if (r.lower !== null) expect(min).toBeLessThan(r.lower);
      if (r.upper !== null) expect(max).toBeGreaterThan(r.upper);
    }
    expect(min).toBeLessThan(-0.01);
    expect(max).toBeGreaterThan(0.01);
  });

  it("draws an interval for every point estimate", () => {
    const [interval, estimate] = opt.series;
    expect(interval.data).toHaveLength(ROWS.length);
    expect(estimate.data).toHaveLength(ROWS.length);
    // An unbounded upper limit extends to the axis edge, not to the estimate.
    expect(interval.data[2][2]).toBe(opt.xAxis.max);
    expect(interval.data[2].slice(3)).toEqual([0, 1]); // upper side open: no cap
  });

  it("names the axis with its unit", () => {
    expect(opt.xAxis.name).toBe("Difference in conversion (pp)");
    expect(() =>
      intervalOption({
        rows: ROWS,
        theme: light,
        fmt: pp,
        axis: " ",
        labels: intervalLabels,
      }),
    ).toThrow();
  });

  it("uses the ratio null value for ratio estimands", () => {
    const ratio = intervalOption({
      rows: [{ key: "rr", label: "RR", estimate: 1.1, lower: 1.02, upper: 1.19 }],
      theme: light,
      fmt: createFormatter("en", "ratio"),
      axis: "Risk ratio",
      nullValue: 1,
      labels: intervalLabels,
    }) as AnyOption;
    expect(ratio.xAxis.min).toBeLessThan(1);
    expect(ratio.series[0].markLine.data[0].xAxis).toBe(1);
  });
});

describe("power curve", () => {
  const opt = powerCurveOption({
    points: POWER_POINTS,
    theme: light,
    xFmt: count,
    powerFmt: power,
    xAxis: "Sample size per arm",
    powerAxis: "Power",
    targetPower: 0.8,
    designX: 14500,
    labels: { target: "Target power", design: "Planned n", power: "Power" },
  }) as AnyOption;

  it("keeps the power axis on [0, 1]", () => {
    expect(opt.yAxis.min).toBe(0);
    expect(opt.yAxis.max).toBe(1);
    expect(opt.yAxis.name).toBe("Power (%)");
  });

  it("rejects values outside [0, 1]", () => {
    expect(() =>
      powerCurveOption({
        points: [
          { x: 1, y: 0.2 },
          { x: 2, y: 1.2 },
        ],
        theme: light,
        xFmt: count,
        powerFmt: power,
        xAxis: "n",
        powerAxis: "Power",
        labels: { target: "t", design: "d", power: "p" },
      }),
    ).toThrow();
  });
});

describe("rate by variant", () => {
  const opt = rateByVariantOption({
    variants: VARIANTS,
    theme: light,
    fmt: pct,
    axis: "Conversion rate",
    labels: { rate: "Conversion rate", interval: "95% CI" },
  }) as AnyOption;

  it("starts the rate axis at zero and never caps the top below an interval", () => {
    expect(opt.yAxis.min).toBe(0);
    expect(opt.yAxis.max).toBeUndefined();
    expect(opt.series[1].encode).toEqual({ x: 0, y: [1, 2] });
  });

  it("shows intervals only where supplied", () => {
    expect(opt.series[1].data).toHaveLength(2);
    const bare = rateByVariantOption({
      variants: VARIANTS.map((v) => ({
        key: v.key,
        label: v.label,
        rate: v.rate,
        n: v.n,
      })),
      theme: light,
      fmt: pct,
      axis: "Conversion rate",
      labels: { rate: "r", interval: "i" },
    }) as AnyOption;
    expect(bare.series).toHaveLength(1);
  });

  it("uses one colour for all arms", () => {
    expect(opt.series[0].itemStyle.color).toBe(light.series[0]);
  });
});

/** Deterministic server-side SVG render (ECharts SSR) for visual snapshots. */
function renderSvg(option: ChartOption, width = 640, height = 280): string {
  const chart = echarts.init(null, null, { renderer: "svg", ssr: true, width, height });
  chart.setOption(option);
  const svg = chart.renderToSVGString();
  chart.dispose();
  return svg;
}

describe.each(["light", "dark"] as const)("visual snapshots — %s", (name) => {
  const theme = THEMES[name];
  const snap = (id: string) => `./__snapshots__/${id}.${name}.svg`;

  it("CI plot", async () => {
    const svg = renderSvg(
      intervalOption({
        rows: [ROWS[0]],
        theme,
        fmt: pp,
        axis: "Difference in conversion",
        mde: 0.01,
        labels: intervalLabels,
      }),
      640,
      160,
    );
    await expect(svg).toMatchFileSnapshot(snap("ci-plot"));
  });

  it("forest plot", async () => {
    const svg = renderSvg(
      intervalOption({
        rows: ROWS,
        theme,
        fmt: pp,
        axis: "Difference in conversion",
        labels: intervalLabels,
      }),
    );
    await expect(svg).toMatchFileSnapshot(snap("forest-plot"));
  });

  it("power curve", async () => {
    const svg = renderSvg(
      powerCurveOption({
        points: POWER_POINTS,
        theme,
        xFmt: count,
        powerFmt: power,
        xAxis: "Sample size per arm",
        powerAxis: "Power",
        targetPower: 0.8,
        designX: 14500,
        labels: { target: "Target power", design: "Planned n", power: "Power" },
      }),
    );
    await expect(svg).toMatchFileSnapshot(snap("power-curve"));
  });

  it("conversion by variant", async () => {
    const svg = renderSvg(
      rateByVariantOption({
        variants: VARIANTS,
        theme,
        fmt: pct,
        axis: "Conversion rate",
        labels: { rate: "Conversion rate", interval: "95% CI" },
      }),
    );
    await expect(svg).toMatchFileSnapshot(snap("conversion-by-variant"));
  });

  it("quality summary", async () => {
    const svg = renderSvg(
      qualitySummaryOption({
        counts: { pass: 9, fail: 1, skipped: 2 },
        theme,
        labels: { pass: "Pass", fail: "Fail", skipped: "Skipped" },
      }),
      640,
      60,
    );
    await expect(svg).toMatchFileSnapshot(snap("quality-summary"));
  });
});

describe("HTML tooltip text safety", () => {
  const attack = '<img src=x onerror="alert(1)"> & synthetic';
  it("escapes interval labels, translated text and custom units", () => {
    const option = intervalOption({
      rows: [{ ...ROWS[0], label: attack }],
      theme: light,
      fmt: createFormatter("en", "number", { unit: attack }),
      axis: "Synthetic effect",
      labels: { ...intervalLabels, estimate: attack },
    });
    const tooltip = option.tooltip.formatter({ dataIndex: 0 });
    expect(tooltip).not.toContain("<img");
    expect(tooltip).toContain("&lt;img");
    expect(tooltip).toContain("&amp; synthetic");
    expect(tooltip).toContain("<br/>");
  });
  it("escapes variant labels and interval text", () => {
    const option = rateByVariantOption({
      variants: [{ ...VARIANTS[0], label: attack }],
      theme: light,
      fmt: pct,
      axis: "Synthetic conversion",
      labels: { rate: attack, interval: attack },
    });
    const tooltip = option.tooltip.formatter({ dataIndex: 0 });
    expect(tooltip).not.toContain("<img");
    expect(tooltip).toContain("&lt;img");
    expect(tooltip).toContain("&quot;");
  });
});

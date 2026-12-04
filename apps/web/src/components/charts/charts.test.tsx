import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { renderWithProviders } from "@/test/render";

import { IntervalPlot } from "./interval-plot";
import { PowerCurve } from "./power-curve";
import { QualityDashboard } from "./quality-dashboard";
import { RateByVariant } from "./rate-by-variant";

// jsdom cannot lay out SVG; the chart host is replaced by its accessible surface.
// Real rendering is covered by SSR SVG snapshots (options.test.ts) and browser smoke.
const built: unknown[] = [];
vi.mock("./echart", () => ({
  EChart: ({ label, build }: { label: string; build: (t: unknown) => unknown }) => {
    built.push(
      build({
        text: "#000000",
        muted: "#555555",
        axis: "#555555",
        grid: "#dddddd",
        surface: "#ffffff",
        series: ["#0072b2", "#d55e00", "#009e73", "#cc79a7"],
        success: "#047857",
        warning: "#a14b06",
        danger: "#b91c1c",
        neutral: "#555555",
      }),
    );
    return <div role="img" aria-label={label} />;
  },
}));

// Synthetic illustration values.
const rows = [
  { key: "a", label: "B vs A", estimate: 0.012, lower: 0.0028, upper: 0.0212 },
  { key: "c", label: "C vs A", estimate: 0.006, lower: -0.001, upper: null },
  { key: "d", label: "D vs A", estimate: null, lower: null, upper: null },
];

describe("IntervalPlot", () => {
  it("summarises the chart, lists every value and flags pointwise intervals", async () => {
    const { container } = renderWithProviders(
      <IntervalPlot
        title="Primary metric"
        axis="Difference"
        rows={rows}
        level={0.95}
        mde={0.01}
      />,
    );
    expect(
      screen.getByRole("img", {
        name: "2 estimates with 95% confidence intervals on an axis of Difference (pp). The reference line marks no difference.",
      }),
    ).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByRole("rowheader", { name: "B vs A" })).toBeInTheDocument();
    expect(within(table).getByText("+1.20 pp")).toBeInTheDocument();
    expect(within(table).getByText("+0.28 pp")).toBeInTheDocument();
    expect(within(table).getByText("Unbounded")).toBeInTheDocument();
    expect(within(table).getByText("Not estimable")).toBeInTheDocument();
    expect(screen.getByText(/Intervals are pointwise/)).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("formats in pt-BR and omits the pointwise note for one estimate", () => {
    renderWithProviders(
      <IntervalPlot title="Métrica" axis="Diferença" rows={[rows[0]]} level={0.95} />,
      { locale: "pt-BR" },
    );
    expect(screen.getByText("+1,20 pp")).toBeInTheDocument();
    expect(screen.queryByText(/pontuais/)).toBeNull();
    expect(screen.getByText("Mostrar tabela de dados")).toBeInTheDocument();
  });

  it("shows an empty state when nothing is estimable", () => {
    renderWithProviders(
      <IntervalPlot title="Primary" axis="Difference" rows={[rows[2]]} level={0.95} />,
    );
    expect(screen.getByText("No estimates to plot.")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("PowerCurve", () => {
  it("labels power as prospective and tabulates the curve", async () => {
    const points = [
      { x: 1000, y: 0.2 },
      { x: 5000, y: 0.6 },
      { x: 10000, y: 0.85 },
    ];
    const { container } = renderWithProviders(
      <PowerCurve
        title="Power"
        points={points}
        xAxis="Sample size per arm"
        targetPower={0.8}
      />,
    );
    expect(screen.getByText(/Never computed from observed results/)).toBeInTheDocument();
    expect(
      screen.getByRole("img", {
        name: "Prospective power curve: 3 points, Sample size per arm from 1,000 to 10,000, power from 20.0% to 85.0%.",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("85.0%")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});

describe("RateByVariant", () => {
  const variants = [
    { key: "c", label: "Control", rate: 0.12, n: 10000 },
    { key: "t", label: "Treatment", rate: 0.132, n: 10000 },
  ];

  it("says when bars have no interval and builds a zero-based axis", async () => {
    const { container } = renderWithProviders(
      <RateByVariant title="Conversion" axis="Conversion rate" variants={variants} />,
    );
    expect(screen.getByText(/No interval was supplied/)).toBeInTheDocument();
    expect(screen.getByText("13.20%")).toBeInTheDocument();
    expect(screen.getAllByText("10,000", { selector: "td" })).toHaveLength(2);
    const option = built.at(-1) as { yAxis: { min: number } };
    expect(option.yAxis.min).toBe(0);
    await expectNoAxeViolations(container);
  });

  it("tabulates supplied intervals", () => {
    renderWithProviders(
      <RateByVariant
        title="Conversion"
        axis="Conversion rate"
        variants={[{ ...variants[0], lower: 0.1137, upper: 0.1265 }, variants[1]]}
      />,
    );
    expect(screen.getByText("[11.37%, 12.65%]")).toBeInTheDocument();
    expect(screen.queryByText(/No interval was supplied/)).toBeNull();
  });
});

describe("QualityDashboard", () => {
  const report = {
    overall_status: "invalid" as const,
    blocks_confirmatory: true,
    summary: "synthetic",
    checks: [
      {
        id: "DQ-01",
        name: "Sample ratio mismatch",
        status: "fail" as const,
        severity: "critical" as const,
        message: "SRM detected",
        evidence: {},
        reference: null,
        required: true,
      },
      {
        id: "DQ-02",
        name: "Duplicate units",
        status: "pass" as const,
        severity: "info" as const,
        message: "No duplicates",
        evidence: {},
        reference: null,
        required: false,
      },
      {
        id: "DQ-03",
        name: "Timestamps",
        status: "skipped" as const,
        severity: "info" as const,
        message: "No timestamp column",
        evidence: {},
        reference: null,
        required: false,
      },
    ],
  };

  it("summarises outcomes, blocks confirmatory use and marks engine text as English", async () => {
    const { container } = renderWithProviders(<QualityDashboard report={report} />, {
      locale: "pt-BR",
    });
    expect(
      screen.getByRole("img", {
        name: "1 aprovadas, 1 reprovadas e 1 não executadas. Status geral: Inválido.",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/impede conclusões confirmatórias/)).toBeInTheDocument();
    expect(screen.getByText("SRM detected")).toHaveAttribute("lang", "en");
    await expectNoAxeViolations(container);
  });
});

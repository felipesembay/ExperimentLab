import { screen, within } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { expectNoAxeViolations } from "@/test/axe";
import synthetic from "@/test/synthetic-analysis.json";
import type { Schemas } from "@/lib/api/client";
import { ComparisonResult, RunReport } from "./analysis";
import { SimulationReport } from "./simulation";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }));
vi.mock("@/components/charts/echart", () => ({
  EChart: ({ label }: { label: string }) => <div role="img" aria-label={label} />,
}));
// Actual core outputs for explicitly synthetic counts 20/100 vs 30/100 and
// arange(30) vs arange(30)+2. Bootstrap R=1000, seed=42; MC R=100, seed=42.
function comparison(
  key: "binary" | "welch" | "fisher" | "rank" | "bootstrap",
): Schemas["Comparison"] {
  return {
    metric_key: "synthetic_outcome",
    treatment: "synthetic_treatment",
    role: "primary",
    missing_outcomes_excluded: 0,
    result: synthetic[key] as Schemas["AnalysisResult"],
    error: null,
  };
}
describe("analysis reports", () => {
  it.each(["binary", "welch", "bootstrap"] as const)(
    "pairs %s estimates with compatible intervals",
    async (key) => {
      const { container } = renderWithProviders(
        <ComparisonResult comparison={comparison(key)} />,
      );
      expect(screen.getByText("Estimated absolute difference")).toBeVisible();
      expect(screen.getByText("Effect estimate and pointwise interval")).toBeVisible();
      expect(screen.getByText("95% confidence interval")).toBeVisible();
      await expectNoAxeViolations(container);
    },
  );
  it("keeps raw and adjusted p-values distinct", () => {
    const data = comparison("binary");
    data.result = {
      ...data.result!,
      extra: { ...data.result!.extra, adjusted_p_value: 0.1234567 },
    };
    renderWithProviders(<ComparisonResult comparison={data} />);
    expect(screen.getByText("Raw p-value").nextElementSibling).not.toHaveTextContent(
      "0.1234567",
    );
    expect(screen.getByText("Adjusted p-value").nextElementSibling).toHaveTextContent(
      "0.1234567",
    );
  });
  it.each(["fisher", "rank"] as const)(
    "does not plot %s on a mean-difference axis",
    (key) => {
      renderWithProviders(<ComparisonResult comparison={comparison(key)} />);
      expect(screen.queryByText("Estimated absolute difference")).toBeNull();
      expect(
        screen.queryByRole("heading", { name: "Effect estimate and pointwise interval" }),
      ).toBeNull();
      expect(screen.getByText(synthetic[key].estimand)).toBeVisible();
      if (key === "rank")
        expect(screen.getByText(/Hodges–Lehmann location shift/)).toBeVisible();
    },
  );
  it("handles non-estimable results without manufacturing zeros", () => {
    renderWithProviders(
      <ComparisonResult
        comparison={{
          ...comparison("binary"),
          result: null,
          error: "invalid_metric_data",
        }}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(
      "not estimable (invalid_metric_data)",
    );
    expect(screen.queryByRole("img")).toBeNull();
  });
  it.each(["queued", "running", "failed"] as const)(
    "shows %s without an inference result",
    (status) => {
      renderWithProviders(
        <RunReport
          run={
            {
              id: "synthetic-run",
              status,
              classification: "synthetic",
              error_code: status === "failed" ? "timeout" : null,
              result: null,
            } as Schemas["RunView"]
          }
        />,
      );
      expect(screen.getByRole("status")).toHaveTextContent(
        { queued: "Queued", running: "Running", failed: "Failed" }[status],
      );
      expect(screen.queryByRole("img")).toBeNull();
      if (status === "failed")
        expect(screen.getByRole("alert")).toHaveTextContent("timeout");
    },
  );
  it("places invalid quality before exploratory inference and provides no release action", async () => {
    const run = {
      id: "synthetic-run",
      status: "succeeded",
      classification: "synthetic",
      run_type: "frequentist",
      result: {
        quality: {
          schema_version: "1.0",
          overall_status: "invalid",
          checks: [],
          warnings: [],
          summary: "Synthetic multi-assignment",
        },
        confirmatory: false,
        not_confirmatory_reasons: ["invalid_quality"],
        comparisons: [comparison("binary")],
        warnings: [],
        families: {},
        provenance: {},
      },
    } as unknown as Schemas["RunView"];
    const { container } = renderWithProviders(<RunReport run={run} />);
    expect(screen.getByText("Exploratory")).toBeVisible();
    expect(screen.getByText("invalid_quality")).toBeVisible();
    const quality = screen.getByText("Data quality checks");
    const inference = screen.getByRole("heading", { name: /synthetic_outcome/ });
    expect(
      quality.compareDocumentPosition(inference) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: /ship|release/i })).toBeNull();
    await expectNoAxeViolations(container);
  });
});
describe("simulation report", () => {
  it("labels synthetic output, MC SE and target bands separately in pt-BR", async () => {
    const job = {
      id: "synthetic-job",
      status: "succeeded",
      parameters: synthetic.simulation.parameters,
      result: synthetic.simulation,
    } as unknown as Schemas["SimulationView"];
    const { container } = renderWithProviders(<SimulationReport job={job} />, {
      locale: "pt-BR",
    });
    expect(screen.getByText("Dados sintéticos")).toBeVisible();
    const table = screen.getByRole("table");
    expect(
      within(table).getByRole("columnheader", { name: "Erro padrão Monte Carlo" }),
    ).toBeVisible();
    expect(
      within(table).getByRole("columnheader", { name: "Faixa-alvo de validação" }),
    ).toBeVisible();
    expect(screen.getByText(/não intervalos de confiança para efeitos/)).toBeVisible();
    expect(
      within(table).getByRole("rowheader", { name: "Raiz do erro quadrático médio" }),
    ).toBeVisible();
    await expectNoAxeViolations(container);
  });
});

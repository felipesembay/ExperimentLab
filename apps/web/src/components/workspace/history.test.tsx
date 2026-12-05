import { screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import type { AnchorHTMLAttributes } from "react";
import { renderWithProviders } from "@/test/render";
import { expectNoAxeViolations } from "@/test/axe";
import { apiGet, apiWrite, ApiError, type Schemas } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { HistoryPage, RunActions, ComparisonReport } from "./history";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, ...props }: AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a href={typeof href === "string" ? href : "/analysis"} {...props} />
  ),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  apiGet: vi.fn(),
  apiWrite: vi.fn(),
}));
vi.mock("@/lib/api/workspace", () => ({ useSession: vi.fn() }));
const entry = (i: number) => ({
  id: `00000000-0000-0000-0000-${String(i).padStart(12, "0")}`,
  created_at: "2026-12-04T12:00:00Z",
  method: "two_proportion_ztest",
  classification: "synthetic",
  confirmatory: false,
  status: "succeeded",
  run_type: "frequentist",
});
const problem = {
  type: "about:blank",
  title: "Conflict",
  status: 409,
  detail: "exact_replay_unavailable",
  instance: "synthetic",
  request_id: "synthetic",
};
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(useSession).mockReturnValue({
    data: { authenticated: true, user: { id: "synthetic-owner" } },
    isPending: false,
    error: null,
  } as ReturnType<typeof useSession>);
  vi.mocked(apiGet).mockImplementation(async (path) =>
    path === "/experiments"
      ? { experiments: [] }
      : path === "/runs/compare"
        ? {
            runs: [],
            same_inputs: false,
            differing_inputs: ["seed"],
            exact_output_match: null,
            note: "Synthetic comparison",
          }
        : ({ runs: [entry(1), entry(2)], offset: 0, limit: 20 } as never),
  );
});

describe("history workspace", () => {
  it("requires authentication before requesting private history", () => {
    vi.mocked(useSession).mockReturnValue({
      data: { authenticated: false },
      isPending: false,
      error: null,
    } as ReturnType<typeof useSession>);
    renderWithProviders(<HistoryPage />);
    expect(screen.getByText(/Sign in/)).toBeVisible();
    expect(apiGet).not.toHaveBeenCalled();
  });
  it("filters, compares in selected order and clears selection", async () => {
    const { container } = renderWithProviders(<HistoryPage />);
    await screen.findByRole("checkbox", { name: `Select run ${entry(1).id}` });
    fireEvent.click(screen.getByRole("checkbox", { name: `Select run ${entry(2).id}` }));
    fireEvent.click(screen.getByRole("checkbox", { name: `Select run ${entry(1).id}` }));
    fireEvent.click(screen.getByRole("button", { name: "Compare selected runs" }));
    await waitFor(() =>
      expect(apiGet).toHaveBeenCalledWith(
        "/runs/compare",
        expect.objectContaining({ query: { ids: [entry(2).id, entry(1).id] } }),
      ),
    );
    await screen.findByText("Side-by-side comparison");
    expect(screen.getByText("seed")).toBeVisible();
    fireEvent.change(screen.getByLabelText("Run status"), {
      target: { value: "failed" },
    });
    await waitFor(() =>
      expect(apiGet).toHaveBeenCalledWith(
        "/runs",
        expect.objectContaining({ query: { limit: 20, offset: 0, status: "failed" } }),
      ),
    );
    fireEvent.click(screen.getByRole("button", { name: "Clear selection" }));
    expect(screen.getByRole("button", { name: "Compare selected runs" })).toBeDisabled();
    expect(screen.queryByText("Side-by-side comparison")).toBeNull();
    await expectNoAxeViolations(container);
  });
  it("bounds comparison to ten selections", async () => {
    vi.mocked(apiGet).mockImplementation(async (path) =>
      path === "/experiments"
        ? { experiments: [] }
        : ({
            runs: Array.from({ length: 11 }, (_, i) => entry(i + 1)),
            offset: 0,
            limit: 20,
          } as never),
    );
    renderWithProviders(<HistoryPage />);
    await screen.findByRole("checkbox", { name: `Select run ${entry(1).id}` });
    const checks = screen.getAllByRole("checkbox");
    for (const check of checks.slice(0, 10)) fireEvent.click(check);
    expect(checks[10]).toBeDisabled();
  });
});
describe("saved run actions", () => {
  it("submits a replay with no parameter overrides", async () => {
    const onReplay = vi.fn();
    vi.mocked(apiWrite).mockResolvedValue({ id: entry(2).id });
    renderWithProviders(
      <RunActions run={{ ...entry(1) } as Schemas["RunView"]} onReplay={onReplay} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Replay exact inputs" }));
    await waitFor(() => expect(onReplay).toHaveBeenCalledWith(entry(2).id));
    expect(apiWrite).toHaveBeenCalledWith(
      "/runs/{identifier}/rerun",
      "POST",
      {},
      { identifier: entry(1).id },
    );
  });
  it("surfaces build-conflict errors and never retries replay", async () => {
    vi.mocked(apiWrite).mockRejectedValue(new ApiError("problem", 409, problem));
    renderWithProviders(
      <RunActions run={{ ...entry(1) } as Schemas["RunView"]} onReplay={vi.fn()} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Replay exact inputs" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("409");
    expect(apiWrite).toHaveBeenCalledTimes(1);
  });
  it.each(["queued", "running", "failed"])(
    "disables replay/export for %s runs",
    (status) => {
      renderWithProviders(
        <RunActions
          run={{ ...entry(1), status } as Schemas["RunView"]}
          onReplay={vi.fn()}
        />,
      );
      expect(screen.getByRole("button", { name: "Replay exact inputs" })).toBeDisabled();
      expect(screen.getByRole("button", { name: "Download results" })).toBeDisabled();
    },
  );
});
describe("comparison semantics", () => {
  it.each([true, false, null])("preserves server equality metadata %s", (match) => {
    renderWithProviders(
      <ComparisonReport
        comparison={{
          runs: [],
          same_inputs: match !== null,
          differing_inputs: match === null ? ["plan_hash"] : [],
          exact_output_match: match,
          note: "Synthetic illustration",
        }}
      />,
    );
    const label = screen.getByText("Exact statistical output match");
    expect(label.nextElementSibling).toHaveTextContent(
      match === null ? "Not evaluated" : match ? "Yes" : "No",
    );
    expect(screen.getByText(/does not pool results/)).toBeVisible();
  });
});

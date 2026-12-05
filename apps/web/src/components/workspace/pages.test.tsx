import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, afterEach } from "vitest";
import { renderWithProviders } from "@/test/render";
import { expectNoAxeViolations } from "@/test/axe";
import { emptyPlan } from "@/lib/plan";
import type { Schemas } from "@/lib/api/client";
import { MappingEditor } from "./datasets";
import { PlanEditor } from "./designer";
import { PowerAnalysis } from "./power";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "synthetic-dataset" }),
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, ...props }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a href={href} {...props} />
  ),
  useRouter: () => ({ push: vi.fn() }),
}));
afterEach(() => vi.unstubAllGlobals());
const problem = {
  type: "about:blank",
  title: "Conflict",
  status: 409,
  detail: "stale_plan_hash",
  instance: "synthetic",
  request_id: "synthetic-request",
};
function saved(): Schemas["ExperimentDetail"] {
  const plan = emptyPlan();
  plan.name = "Synthetic experiment";
  plan.hypothesis_null = "Synthetic null";
  plan.hypothesis_alternative = "Synthetic alternative";
  plan.arms[0].name = "Control";
  plan.arms[1].name = "Treatment";
  plan.primary_metric = {
    ...plan.primary_metric,
    key: "outcome",
    name: "Outcome",
    column: "outcome",
  };
  return {
    experiment: {
      id: "synthetic-experiment",
      owner_id: "synthetic-owner",
      name: plan.name,
      status: "draft",
      created_at: "2026-12-04T12:00:00Z",
    },
    latest_plan: {
      id: "synthetic-plan",
      experiment_id: "synthetic-experiment",
      version: 1,
      plan,
      content_hash: null,
      current_hash: "a".repeat(64),
      locked_at: null,
      change_reason: null,
      created_at: "2026-12-04T12:00:00Z",
    },
  };
}

describe("workspace forms", () => {
  it("retains draft edits and reason when the server rejects a stale hash", async () => {
    const user = userEvent.setup();
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: "synthetic" })))
      .mockResolvedValueOnce(new Response(JSON.stringify(problem), { status: 409 }));
    vi.stubGlobal("fetch", fetcher);
    renderWithProviders(<PlanEditor detail={saved()} onCreated={vi.fn()} />);
    await user.clear(screen.getByLabelText("Experiment name"));
    await user.type(screen.getByLabelText("Experiment name"), "Synthetic revised");
    await user.type(screen.getByLabelText("Reason for change"), "Synthetic review");
    expect(screen.getByRole("button", { name: "Lock saved plan" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Save draft" }));
    await screen.findByText(/stale_plan_hash/);
    expect(screen.getByLabelText("Experiment name")).toHaveValue("Synthetic revised");
    expect(screen.getByLabelText("Reason for change")).toHaveValue("Synthetic review");
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toMatchObject({
      expected_hash: "a".repeat(64),
      change_reason: "Synthetic review",
      plan: { name: "Synthetic revised" },
    });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("locks only the saved hash and keeps locked plans read-only", async () => {
    const user = userEvent.setup();
    const detail = saved();
    detail.latest_plan.locked_at = "2026-12-04T12:00:00Z";
    detail.latest_plan.content_hash = "a".repeat(64);
    const { container } = renderWithProviders(
      <PlanEditor detail={detail} onCreated={vi.fn()} />,
    );
    expect(screen.getByLabelText("Experiment name")).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: "Lock saved plan" }),
    ).not.toBeInTheDocument();
    await expectNoAxeViolations(container);
    await user.click(screen.getByRole("button", { name: "Create new version" }));
    expect(screen.getByLabelText("Experiment name")).toBeEnabled();
    expect(screen.getByLabelText("Reason for change")).toBeRequired();
  });
  it("saves exact treatment labels and optional pre-treatment roles", async () => {
    const user = userEvent.setup();
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: "synthetic" })))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "synthetic-mapping" }), { status: 201 }),
      );
    vi.stubGlobal("fetch", fetcher);
    const { container } = renderWithProviders(
      <MappingEditor
        version="synthetic-version"
        columns={["id", "arm", "outcome", "before"]}
      />,
    );
    await user.selectOptions(screen.getByLabelText("Unit identifier column"), "id");
    await user.selectOptions(screen.getByLabelText("Treatment column"), "arm");
    const outcomes = screen.getByRole("group", {
      name: "Outcome columns (at least one)",
    });
    await user.click(within(outcomes).getByLabelText("outcome"));
    await user.type(screen.getByLabelText("Raw value 1"), "0");
    await user.type(screen.getByLabelText("Plan arm key 1"), "control");
    await user.type(screen.getByLabelText("Raw value 2"), "1");
    await user.type(screen.getByLabelText("Plan arm key 2"), "treatment");
    await expectNoAxeViolations(container);
    await user.click(screen.getByRole("button", { name: "Save new mapping" }));
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toMatchObject({
      user_id: "id",
      treatment: "arm",
      outcomes: ["outcome"],
      treatment_labels: { "0": "control", "1": "treatment" },
    });
  });
  it("exposes prospective controls in pt-BR with accessible labels", async () => {
    const { container } = renderWithProviders(<PowerAnalysis />, { locale: "pt-BR" });
    expect(screen.getByRole("heading", { name: "Análise de poder" })).toBeVisible();
    expect(screen.getByLabelText("Nível de significância α (fração)")).toHaveValue(0.05);
    await expectNoAxeViolations(container);
  });
});

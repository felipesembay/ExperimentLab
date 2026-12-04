import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/client";
import { expectNoAxeViolations } from "@/test/axe";
import { renderWithProviders } from "@/test/render";

import { EmptyState } from "./empty-state";
import { ErrorState } from "./error-state";
import { GlossaryHint } from "./glossary-hint";
import { LoadingState } from "./loading-state";
import { StatusBadge } from "./status-badge";

describe("LoadingState", () => {
  it("is a busy status region with a localized label", async () => {
    const { container } = renderWithProviders(<LoadingState />, { locale: "pt-BR" });
    const region = screen.getByRole("status");
    expect(region).toHaveAttribute("aria-busy", "true");
    expect(region).toHaveTextContent("Carregando…");
    await expectNoAxeViolations(container);
  });
});

describe("EmptyState", () => {
  it("shows title, explanation and action", async () => {
    const { container } = renderWithProviders(
      <EmptyState
        title="No runs"
        description="Run an analysis to see results."
        action={<button type="button">Start</button>}
      />,
    );
    expect(screen.getByText("No runs")).toBeVisible();
    expect(screen.getByRole("button", { name: "Start" })).toBeVisible();
    await expectNoAxeViolations(container);
  });
});

describe("ErrorState", () => {
  it("announces the problem and retries on demand", async () => {
    const onRetry = vi.fn();
    const error = new ApiError("problem", 409, {
      type: "about:blank",
      title: "Conflict",
      status: 409,
      detail: "plan_locked",
      instance: "urn:uuid:r",
      request_id: "r-9",
    });
    const { container } = renderWithProviders(
      <ErrorState error={error} onRetry={onRetry} />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "The API answered with an error (409): plan_locked",
    );
    expect(screen.getByText("Request ID: r-9")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledOnce();
    await expectNoAxeViolations(container);
  });

  it("disables retry while retrying and handles unknown errors", () => {
    renderWithProviders(
      <ErrorState error={new Error("x")} onRetry={() => {}} retrying />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(/could not be reached/);
    expect(screen.getByRole("button", { name: "Retry" })).toBeDisabled();
  });
});

describe("StatusBadge", () => {
  const cases = [
    [{ kind: "quality", value: "valid" }, "Valid", "success"],
    [{ kind: "quality", value: "warning" }, "Warning", "warning"],
    [{ kind: "quality", value: "invalid" }, "Invalid", "danger"],
    [
      { kind: "quality", value: "insufficient_information" },
      "Insufficient information",
      "neutral",
    ],
    [{ kind: "check", value: "pass" }, "Pass", "success"],
    [{ kind: "check", value: "fail" }, "Fail", "danger"],
    [{ kind: "check", value: "skipped" }, "Skipped", "neutral"],
    [{ kind: "severity", value: "info" }, "Info", "info"],
    [{ kind: "severity", value: "critical" }, "Critical", "danger"],
    [{ kind: "synthetic" }, "Synthetic data", "synthetic"],
    [{ kind: "exploratory" }, "Exploratory", "warning"],
    [{ kind: "confirmatory" }, "Confirmatory", "info"],
  ] as const;

  it.each(cases)("%o → text %s, tone %s, with icon", (props, text, tone) => {
    const { container } = renderWithProviders(<StatusBadge {...props} />);
    const badge = screen.getByText(text);
    expect(badge).toHaveAttribute("data-tone", tone);
    // Status is never conveyed by colour alone: an icon and text accompany it.
    expect(container.querySelector("svg")).not.toBeNull();
  });

  it("is localized", () => {
    renderWithProviders(<StatusBadge kind="quality" value="insufficient_information" />, {
      locale: "pt-BR",
    });
    expect(screen.getByText("Informação insuficiente")).toBeVisible();
  });
});

describe("GlossaryHint", () => {
  it("opens a definition with keyboard and closes with Escape", async () => {
    const user = userEvent.setup();
    const { container } = renderWithProviders(<GlossaryHint term="pValue" showTerm />);
    const trigger = screen.getByRole("button", { name: "About: p-value" });
    await expectNoAxeViolations(container);
    trigger.focus();
    await user.keyboard("{Enter}");
    expect(
      await screen.findByText(/how often a difference at least this large/),
    ).toBeVisible();
    await user.keyboard("{Escape}");
    expect(screen.queryByText(/how often a difference at least this large/)).toBeNull();
  });

  it("is localized", async () => {
    renderWithProviders(<GlossaryHint term="mde" />, { locale: "pt-BR" });
    await userEvent.click(
      screen.getByRole("button", { name: "Sobre: Efeito mínimo detectável (MDE)" }),
    );
    expect(await screen.findByText(/menor efeito/)).toBeVisible();
  });
});

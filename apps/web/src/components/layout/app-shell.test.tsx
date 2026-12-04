import { screen, within } from "@testing-library/react";
import type { AnchorHTMLAttributes } from "react";
import { describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { renderWithProviders } from "@/test/render";

import { AppShell } from "./app-shell";

// Locale-aware navigation needs the Next router; replace it with plain anchors.
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, ...props }: AnchorHTMLAttributes<HTMLAnchorElement>) => (
    <a href={`/en${href === "/" ? "" : href}`} {...props} />
  ),
  usePathname: () => "/",
  useRouter: () => ({ replace: vi.fn() }),
}));

describe("AppShell", () => {
  it("renders landmarks, active navigation and breadcrumbs", async () => {
    const { container } = renderWithProviders(
      <AppShell>
        <p>child</p>
      </AppShell>,
    );
    expect(screen.getByRole("main")).toHaveTextContent("child");
    expect(screen.getByRole("link", { name: "Skip to main content" })).toHaveAttribute(
      "href",
      "#main-content",
    );
    const nav = screen.getByRole("navigation", { name: "Navigation" });
    expect(within(nav).getByRole("link", { current: "page" })).toHaveTextContent(
      "System status",
    );

    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getByText("System status")).toHaveAttribute(
      "aria-current",
      "page",
    );
    await expectNoAxeViolations(container);
  });

  it("labels every control in pt-BR", () => {
    renderWithProviders(
      <AppShell>
        <p>conteúdo</p>
      </AppShell>,
      { locale: "pt-BR" },
    );
    expect(screen.getByRole("button", { name: "Alterar idioma" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Alterar tema" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Alternar navegação" }).length).toBe(2);
    expect(screen.getByRole("navigation", { name: "Trilha de navegação" })).toBeVisible();
    const nav = screen.getByRole("navigation", { name: "Navegação" });
    expect(within(nav).getByRole("link", { current: "page" })).toHaveTextContent(
      "Status do sistema",
    );
  });
});

import { screen, fireEvent, waitFor } from "@testing-library/react";
import { beforeEach, describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { apiWrite } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { SettingsPage, AllSessions } from "./settings";
const { setTheme, replace } = vi.hoisted(() => ({ setTheme: vi.fn(), replace: vi.fn() }));
vi.mock("next-themes", () => ({ useTheme: () => ({ theme: "system", setTheme }) }));
vi.mock("@/i18n/navigation", () => ({
  usePathname: () => "/settings",
  useRouter: () => ({ replace }),
}));
vi.mock("@/lib/api/workspace", () => ({
  useSession: vi.fn(),
  useDeployment: () => ({
    data: { environment: "local", registration_enabled: true, uploads_enabled: true },
  }),
}));
vi.mock("@/lib/api/client", async (original) => ({
  ...(await original<typeof import("@/lib/api/client")>()),
  apiWrite: vi.fn(),
}));
beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(useSession).mockReturnValue({
    data: { authenticated: false, read_only: true, user: null },
    isPending: false,
    error: null,
  } as ReturnType<typeof useSession>);
});
describe("settings", () => {
  it("provides working local preferences without authenticated account controls", () => {
    renderWithProviders(<SettingsPage />);
    fireEvent.change(screen.getByLabelText("Appearance"), { target: { value: "dark" } });
    expect(setTheme).toHaveBeenCalledWith("dark");
    fireEvent.change(screen.getByLabelText("Interface language"), {
      target: { value: "pt-BR" },
    });
    expect(replace).toHaveBeenCalledWith("/settings", { locale: "pt-BR" });
    expect(screen.queryByRole("button", { name: "Sign out all sessions" })).toBeNull();
    expect(screen.getByText(/not account settings synchronized/)).toBeVisible();
  });
  it("presents actual session identity and expiry", () => {
    vi.mocked(useSession).mockReturnValue({
      data: {
        authenticated: true,
        read_only: false,
        user: { id: "synthetic-owner", email: "synthetic@example.com", locale: "en" },
        expires_at: "2026-12-05T12:00:00Z",
      },
      isPending: false,
      error: null,
    } as ReturnType<typeof useSession>);
    const { container } = renderWithProviders(<SettingsPage />);
    expect(screen.getAllByText("synthetic@example.com")).toHaveLength(2);
    expect(container.querySelector("time")).toHaveAttribute(
      "dateTime",
      "2026-12-05T12:00:00Z",
    );
  });
  it("requires explicit confirmation and honors cancellation before revoking sessions", async () => {
    vi.mocked(apiWrite).mockResolvedValue(undefined);
    renderWithProviders(<AllSessions />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out all sessions" }));
    expect(apiWrite).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(apiWrite).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Sign out all sessions" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm sign out everywhere" }));
    await waitFor(() =>
      expect(apiWrite).toHaveBeenCalledWith("/auth/logout-all", "POST"),
    );
    expect(apiWrite).toHaveBeenCalledTimes(1);
  });
  it("surfaces revocation failure without retrying automatically", async () => {
    vi.mocked(apiWrite).mockRejectedValue(new TypeError("Synthetic network failure"));
    renderWithProviders(<AllSessions />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out all sessions" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm sign out everywhere" }));
    await screen.findByRole("alert");
    expect(apiWrite).toHaveBeenCalledTimes(1);
  });
});

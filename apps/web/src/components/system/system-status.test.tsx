import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { renderWithProviders } from "@/test/render";

import { SystemStatus } from "./system-status";

function mockApi(routes: Record<string, () => Response>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const handler = routes[url];
      if (!handler) throw new TypeError(`unexpected ${url}`);
      return handler();
    }),
  );
}

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": type } });

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SystemStatus", () => {
  it("shows liveness and versions from the API", async () => {
    mockApi({
      "/api/v1/health": () => json({ status: "ok" }),
      "/api/v1/version": () =>
        json({ api_version: "0.1.0", engine_version: "0.1.0", git_sha: null }),
    });
    const { container } = renderWithProviders(<SystemStatus />);
    expect(await screen.findByText("API reachable")).toBeInTheDocument();
    await expectNoAxeViolations(container);
    expect(screen.getAllByText("0.1.0")).toHaveLength(2);
    expect(screen.getByText("Not configured")).toBeInTheDocument();
    // Liveness is never presented as database/worker readiness.
    expect(
      screen.getByText(/does not confirm database or worker readiness/),
    ).toBeVisible();
  });

  it("reports an API problem with its request id, in pt-BR", async () => {
    const problem = {
      type: "about:blank",
      title: "Service Unavailable",
      status: 503,
      detail: "service_unavailable",
      instance: "urn:uuid:req-1",
      request_id: "req-1",
    };
    mockApi({
      "/api/v1/health": () => json(problem, 503, "application/problem+json"),
      "/api/v1/version": () => json(problem, 503, "application/problem+json"),
    });
    renderWithProviders(<SystemStatus />, { locale: "pt-BR" });
    expect(
      await screen.findAllByText("A API respondeu com erro (503): service_unavailable"),
    ).toHaveLength(2);
    expect(screen.getAllByText("ID da requisição: req-1")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Tentar novamente" })).toBeEnabled();
  });

  it("explains an API the web server cannot reach", async () => {
    mockApi({
      "/api/v1/health": () => new Response("Internal Server Error", { status: 500 }),
      "/api/v1/version": () => new Response("Internal Server Error", { status: 500 }),
    });
    renderWithProviders(<SystemStatus />);
    expect(await screen.findAllByText(/did not answer \(HTTP 500\)/)).toHaveLength(2);
  });

  it("explains an unreachable API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    renderWithProviders(<SystemStatus />);
    expect(await screen.findAllByText(/The API could not be reached/)).toHaveLength(2);
  });
});

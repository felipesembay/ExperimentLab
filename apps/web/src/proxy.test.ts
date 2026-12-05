import { describe, it, expect, vi } from "vitest";
import { NextRequest, NextResponse } from "next/server";
vi.mock("next-intl/middleware", () => ({ default: () => () => NextResponse.next() }));
import proxy from "./proxy";
describe("method route guard", () => {
  it.each([
    "/en/documentation/not-allowed",
    "/pt-BR/documentation/missing.md",
    "/en/documentation/%invalid",
    "/en/documentation/conventions/extra",
  ])("rejects unknown document %s before streaming", (path) => {
    const response = proxy(new NextRequest(`http://localhost${path}`));
    expect(response.status).toBe(404);
    expect(response.headers.get("x-middleware-rewrite")).toContain(
      "/__missing_method_document",
    );
  });
  it.each([
    "/en/documentation",
    "/pt-BR/documentation/conventions",
    "/en/history",
    "/en/settings",
  ])("keeps locale negotiation for %s", (path) => {
    const response = proxy(new NextRequest(`http://localhost${path}`));
    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-next")).toBe("1");
  });
});

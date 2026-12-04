import { describe, expect, it, vi } from "vitest";

import { ApiError, apiGet } from "./client";

const problem = {
  type: "about:blank",
  title: "Service Unavailable",
  status: 503,
  detail: "service_unavailable",
  instance: "urn:uuid:abc",
  request_id: "abc",
};

function jsonResponse(body: unknown, status = 200, type = "application/json") {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": type },
  });
}

describe("apiGet", () => {
  it("requests the same-origin versioned path with cookies and no caching", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ status: "ok" }));
    const result = await apiGet("/health", { fetchImpl });
    expect(result).toEqual({ status: "ok" });
    expect(fetchImpl).toHaveBeenCalledWith(
      "/api/v1/health",
      expect.objectContaining({
        method: "GET",
        credentials: "include",
        cache: "no-store",
      }),
    );
  });

  it("surfaces RFC 9457 problems with status and request id", async () => {
    const fetchImpl = vi.fn(async () =>
      jsonResponse(problem, 503, "application/problem+json"),
    );
    const error = await apiGet("/version", { fetchImpl }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ kind: "problem", status: 503, problem });
  });

  it("classifies a 5xx without a problem body as an unavailable API", async () => {
    // What the Next rewrite returns when the API process is down.
    const fetchImpl = vi.fn(
      async () => new Response("Internal Server Error", { status: 500 }),
    );
    await expect(apiGet("/health", { fetchImpl })).rejects.toMatchObject({
      kind: "unavailable",
      status: 500,
      problem: null,
    });
  });

  it("classifies a non-problem 4xx body as an invalid response", async () => {
    const fetchImpl = vi.fn(
      async () => new Response("<html>nope</html>", { status: 404 }),
    );
    await expect(apiGet("/health", { fetchImpl })).rejects.toMatchObject({
      kind: "invalid_response",
      status: 404,
      problem: null,
    });
  });

  it("classifies a successful but non-JSON body as an invalid response", async () => {
    const fetchImpl = vi.fn(async () => new Response("ok", { status: 200 }));
    await expect(apiGet("/health", { fetchImpl })).rejects.toMatchObject({
      kind: "invalid_response",
      status: 200,
    });
  });

  it("classifies fetch failures as network errors", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    await expect(apiGet("/health", { fetchImpl })).rejects.toMatchObject({
      kind: "network",
      status: null,
    });
  });

  it("propagates aborts unchanged so queries can cancel", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new DOMException("aborted", "AbortError");
    });
    await expect(apiGet("/health", { fetchImpl })).rejects.toMatchObject({
      name: "AbortError",
    });
  });
});

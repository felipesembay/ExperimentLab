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

describe("write transport", () => {
  it("encodes path/query values without turning them into routes", async () => {
    const { endpoint } = await import("./client");
    expect(
      endpoint("/datasets/{identifier}", { identifier: "a/b?c" }, { offset: 20 }),
    ).toBe("/api/v1/datasets/a%2Fb%3Fc?offset=20");
    expect(() => endpoint("/datasets/{identifier}")).toThrow("Missing path parameter");
  });
  it("fetches a current CSRF token for every write, without persisting credentials", async () => {
    const { apiWrite } = await import("./client");
    const doFetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ csrf_token: "synthetic-one" }))
      .mockResolvedValueOnce(jsonResponse({ id: "one" }, 201))
      .mockResolvedValueOnce(jsonResponse({ csrf_token: "synthetic-two" }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", doFetch);
    await apiWrite("/experiments", "POST", { plan: "synthetic" });
    await apiWrite("/auth/logout", "POST");
    expect(doFetch).toHaveBeenNthCalledWith(
      2,
      "/api/v1/experiments",
      expect.objectContaining({
        credentials: "include",
        cache: "no-store",
        headers: expect.objectContaining({
          "X-CSRF-Token": "synthetic-one",
          "Content-Type": "application/json",
        }),
      }),
    );
    expect(doFetch).toHaveBeenNthCalledWith(
      4,
      "/api/v1/auth/logout",
      expect.objectContaining({
        headers: expect.objectContaining({ "X-CSRF-Token": "synthetic-two" }),
      }),
    );
    vi.unstubAllGlobals();
  });
  it("lets the browser generate multipart boundaries", async () => {
    const { apiWrite } = await import("./client");
    const form = new FormData();
    form.set("classification", "synthetic");
    const doFetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ csrf_token: "synthetic" }))
      .mockResolvedValueOnce(jsonResponse({ id: "upload" }, 201));
    vi.stubGlobal("fetch", doFetch);
    await apiWrite("/datasets/uploads", "POST", form);
    const options = doFetch.mock.calls[1][1];
    expect(options.body).toBe(form);
    expect(options.headers).not.toHaveProperty("Content-Type");
    vi.unstubAllGlobals();
  });
  it("never retries a rejected or ambiguous write", async () => {
    const { apiWrite } = await import("./client");
    const doFetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ csrf_token: "synthetic" }))
      .mockRejectedValueOnce(new TypeError("connection lost"));
    vi.stubGlobal("fetch", doFetch);
    await expect(apiWrite("/experiments", "POST", {})).rejects.toMatchObject({
      kind: "network",
    });
    expect(doFetch).toHaveBeenCalledTimes(2);
    vi.unstubAllGlobals();
  });
});

describe("history transport", () => {
  it("preserves compare query order and repeated keys", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ runs: [] }));
    await apiGet("/runs/compare", {
      query: { ids: ["first/id", "second?x"] },
      fetchImpl,
    });
    expect(fetchImpl).toHaveBeenCalledWith(
      "/api/v1/runs/compare?ids=first%2Fid&ids=second%3Fx",
      expect.anything(),
    );
  });
  it.each(["json", "csv", "md"] as const)(
    "downloads %s through the authenticated API",
    async (format) => {
      const { apiExport } = await import("./client");
      const media = { json: "application/json", csv: "text/csv", md: "text/markdown" }[
        format
      ];
      const fetchImpl = vi.fn(
        async () =>
          new Response("synthetic result", {
            headers: {
              "Content-Type": media + "; charset=utf-8",
              "Content-Disposition": 'attachment; filename="untrusted.html"',
            },
          }),
      );
      const result = await apiExport("00000000-0000-0000-0000-000000000001", format, {
        fetchImpl,
      });
      expect(result.filename).toBe(
        `analysis-00000000-0000-0000-0000-000000000001.${format}`,
      );
      expect(result.blob.size).toBe(16);
      expect(fetchImpl).toHaveBeenCalledWith(
        expect.stringContaining(`/export?format=${format}`),
        expect.objectContaining({ credentials: "include", cache: "no-store" }),
      );
    },
  );
  it.each([403, 404, 409, 413, 503])(
    "surfaces export error %s without saving an error document",
    async (status) => {
      const { apiExport } = await import("./client");
      const fetchImpl = vi.fn(async () =>
        jsonResponse({ ...problem, status }, status, "application/problem+json"),
      );
      await expect(
        apiExport("00000000-0000-0000-0000-000000000001", "json", { fetchImpl }),
      ).rejects.toMatchObject({ kind: "problem", status });
    },
  );
  it("rejects wrong media, oversized responses and unsafe identifiers", async () => {
    const { apiExport } = await import("./client");
    const id = "00000000-0000-0000-0000-000000000001";
    await expect(
      apiExport(id, "json", {
        fetchImpl: vi.fn(
          async () =>
            new Response("<html>", { headers: { "Content-Type": "text/html" } }),
        ),
      }),
    ).rejects.toMatchObject({ kind: "invalid_response" });
    await expect(
      apiExport(id, "json", {
        fetchImpl: vi.fn(
          async () =>
            new Response("x".repeat(1048577), {
              headers: { "Content-Type": "application/json" },
            }),
        ),
      }),
    ).rejects.toMatchObject({ kind: "invalid_response" });
    const fetchImpl = vi.fn();
    await expect(apiExport("../../path", "json", { fetchImpl })).rejects.toBeInstanceOf(
      ApiError,
    );
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});

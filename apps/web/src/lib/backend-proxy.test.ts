import { describe, it, expect, vi } from "vitest";
import { proxyBackend } from "./backend-proxy";
const secret = "synthetic-proxy-secret-".repeat(3);
const env = {
  VERCEL: "1",
  EXPERIMENTLAB_API_ORIGIN: "https://synthetic-api.example.com",
  EXPERIMENTLAB_PROXY_SECRET: secret,
};
describe("authenticated same-origin backend proxy", () => {
  it("forwards only app cookies and authenticates platform client identity", async () => {
    const fetchImpl = vi.fn(
      async () =>
        new Response('{"synthetic":true}', {
          headers: {
            "Content-Type": "application/json",
            "Set-Cookie":
              "__Host-experimentlab_session=synthetic; Path=/; HttpOnly; Secure; SameSite=Lax",
          },
        }),
    );
    const result = await proxyBackend(
      new Request("https://frontend.example.com/api/v1/runs/compare?ids=a&ids=b", {
        headers: {
          Cookie:
            "__Host-experimentlab_session=synthetic; vercel_private_cookie=private; NEXT_LOCALE=en",
          "x-vercel-forwarded-for": "203.0.113.1",
          "x-experimentlab-client-ip": "198.51.100.5",
          "x-experimentlab-proxy-key": "forged",
        },
      }),
      ["runs", "compare"],
      env,
      fetchImpl,
    );
    expect(result.status).toBe(200);
    expect(result.headers.get("Set-Cookie")).toContain("HttpOnly; Secure");
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [URL, RequestInit];
    expect(url.toString()).toBe(
      "https://synthetic-api.example.com/api/v1/runs/compare?ids=a&ids=b",
    );
    const headers = new Headers(init.headers);
    expect(headers.get("Cookie")).toBe("__Host-experimentlab_session=synthetic");
    expect(headers.get("x-experimentlab-client-ip")).toBe("203.0.113.1");
    expect(headers.get("x-experimentlab-proxy-key")).toBe(secret);
    expect(await result.text()).not.toContain(secret);
  });
  it.each([
    { ...env, EXPERIMENTLAB_PROXY_SECRET: "" },
    { ...env, EXPERIMENTLAB_API_ORIGIN: "http://api.invalid" },
    { ...env, EXPERIMENTLAB_API_ORIGIN: "https://user:password@api.invalid" },
  ])("refuses unsafe hosted configuration", async (environment) => {
    const fetchImpl = vi.fn();
    expect(
      (
        await proxyBackend(
          new Request("https://front.invalid/api/v1/health"),
          ["health"],
          environment,
          fetchImpl,
        )
      ).status,
    ).toBe(503);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
  it("does not trust client-supplied forwarding on native development", async () => {
    const fetchImpl = vi.fn(async () => new Response("{}"));
    await proxyBackend(
      new Request("http://localhost/api/v1/auth/session", {
        headers: { "x-forwarded-for": "203.0.113.99" },
      }),
      ["auth", "session"],
      { EXPERIMENTLAB_PROXY_SECRET: secret },
      fetchImpl,
    );
    const init = (fetchImpl.mock.calls[0] as unknown as [URL, RequestInit])[1];
    expect(new Headers(init.headers).get("x-experimentlab-client-ip")).toBe("127.0.0.1");
  });
  it("caps streamed bodies before contacting upstream", async () => {
    const fetchImpl = vi.fn();
    const body = new Uint8Array(4 * 1024 * 1024 + 1);
    const result = await proxyBackend(
      new Request("https://frontend.example.com/api/v1/datasets/uploads", {
        method: "POST",
        body,
        headers: { "x-vercel-forwarded-for": "203.0.113.1" },
      }),
      ["datasets", "uploads"],
      env,
      fetchImpl,
    );
    expect(result.status).toBe(413);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
  it("preserves native uploads above the hosted body allowance", async () => {
    const fetchImpl = vi.fn(async () => new Response("{}"));
    const body = new Uint8Array(5 * 1024 * 1024);
    const result = await proxyBackend(
      new Request("http://localhost/api/v1/datasets/uploads", { method: "POST", body }),
      ["datasets", "uploads"],
      {},
      fetchImpl,
    );
    expect(result.status).toBe(200);
    const init = (fetchImpl.mock.calls[0] as unknown as [URL, RequestInit])[1];
    expect(init.body).toHaveLength(body.byteLength);
  });
  it("prevents path escape and external redirect forwarding", async () => {
    const fetchImpl = vi.fn(
      async () =>
        new Response(null, {
          status: 307,
          headers: { Location: "https://external.invalid/" },
        }),
    );
    expect(
      (
        await proxyBackend(
          new Request("http://localhost/api/v1/auth"),
          ["..", "private"],
          {},
          fetchImpl,
        )
      ).status,
    ).toBe(400);
    expect(fetchImpl).not.toHaveBeenCalled();
    expect(
      (
        await proxyBackend(
          new Request("http://localhost/api/v1/auth"),
          ["auth"],
          {},
          fetchImpl,
        )
      ).status,
    ).toBe(502);
  });
  it("surfaces backend failures and network errors without credentials", async () => {
    const request = new Request("http://localhost/api/v1/auth");
    expect(
      (
        await proxyBackend(
          request,
          ["auth"],
          {},
          vi.fn(
            async () =>
              new Response("{}", { status: 429, headers: { "Retry-After": "60" } }),
          ),
        )
      ).headers.get("Retry-After"),
    ).toBe("60");
    expect(
      (
        await proxyBackend(
          request,
          ["auth"],
          {},
          vi.fn(async () => {
            throw new Error("synthetic private connection detail");
          }),
        )
      ).status,
    ).toBe(503);
  });
});

import { isIP } from "node:net";

const HOSTED_MAX_BODY = 4 * 1024 * 1024;
// Preserve the native 20 MiB upload allowance, including multipart framing.
const NATIVE_MAX_BODY = 21 * 1024 * 1024;
const RESPONSE_HEADERS = [
  "content-type",
  "content-disposition",
  "retry-after",
  "x-request-id",
  "x-content-type-options",
];
function failure(status: number) {
  return Response.json(
    {
      type: "about:blank",
      title: "API unavailable",
      status,
      detail: "The API request could not be completed.",
      instance: "urn:experimentlab:proxy",
      request_id: crypto.randomUUID(),
    },
    { status, headers: { "Cache-Control": "no-store" } },
  );
}
export async function proxyBackend(
  request: Request,
  path: string[],
  environment: Readonly<Record<string, string | undefined>> = process.env,
  fetchImpl: typeof fetch = fetch,
): Promise<Response> {
  try {
    const origin = new URL(
      environment.EXPERIMENTLAB_API_ORIGIN ?? "http://127.0.0.1:8000",
    );
    if (
      !["http:", "https:"].includes(origin.protocol) ||
      origin.username ||
      origin.password ||
      origin.search ||
      origin.hash ||
      origin.pathname !== "/"
    )
      return failure(503);
    const hosted = environment.VERCEL === "1";
    const maxBody = hosted ? HOSTED_MAX_BODY : NATIVE_MAX_BODY;
    const secret = environment.EXPERIMENTLAB_PROXY_SECRET;
    if (hosted && (origin.protocol !== "https:" || !secret || secret.length < 32))
      return failure(503);
    if (
      path.some(
        (segment) =>
          !segment ||
          segment === "." ||
          segment === ".." ||
          /[\\/\x00-\x1f]/.test(segment),
      )
    )
      return failure(400);
    const url = new URL("/api/v1/" + path.map(encodeURIComponent).join("/"), origin);
    url.search = new URL(request.url).search;
    const headers = new Headers();
    for (const name of [
      "accept",
      "content-type",
      "origin",
      "x-csrf-token",
      "accept-language",
    ]) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    const cookies = (request.headers.get("cookie") ?? "")
      .split(";")
      .map((c) => c.trim())
      .filter((c) => /^(?:__Host-experimentlab_session|experimentlab_session)=/.test(c));
    if (cookies.length) headers.set("cookie", cookies.join("; "));
    if (secret) {
      const client = hosted
        ? (
            request.headers.get("x-vercel-forwarded-for") ??
            request.headers.get("x-forwarded-for") ??
            ""
          )
            .split(",")[0]
            .trim()
        : "127.0.0.1";
      if (!isIP(client)) return failure(503);
      headers.set("x-experimentlab-proxy-key", secret);
      headers.set("x-experimentlab-client-ip", client);
    }
    let body: Uint8Array | undefined;
    if (!["GET", "HEAD"].includes(request.method)) {
      if (Number(request.headers.get("content-length") ?? 0) > maxBody)
        return failure(413);
      const reader = request.body?.getReader();
      const chunks: Uint8Array[] = [];
      let size = 0;
      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          size += value.byteLength;
          if (size > maxBody) {
            await reader.cancel();
            return failure(413);
          }
          chunks.push(value);
        }
      }
      body = new Uint8Array(size);
      let offset = 0;
      for (const chunk of chunks) {
        body.set(chunk, offset);
        offset += chunk.byteLength;
      }
    }
    const upstream = await fetchImpl(url, {
      method: request.method,
      headers,
      body: body as BodyInit | undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(25000),
    });
    const output = new Headers({ "Cache-Control": "no-store" });
    for (const name of RESPONSE_HEADERS) {
      const value = upstream.headers.get(name);
      if (value) output.set(name, value);
    }
    for (const cookie of upstream.headers.getSetCookie())
      output.append("Set-Cookie", cookie);
    const location = upstream.headers.get("location");
    if (location) {
      const redirect = new URL(location, url);
      if (redirect.origin !== origin.origin || !redirect.pathname.startsWith("/api/v1/"))
        return failure(502);
      output.set("Location", redirect.pathname + redirect.search);
    }
    return new Response(upstream.body, { status: upstream.status, headers: output });
  } catch {
    return failure(503);
  }
}

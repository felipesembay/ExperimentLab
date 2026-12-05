import type { NextConfig } from "next";
import { join } from "node:path";
import { METHOD_DOCUMENTS } from "./src/lib/method-documents";
import createNextIntlPlugin from "next-intl/plugin";

/**
 * Browser requests go to same-origin `/api/v1/*`, which Next rewrites to the API.
 * Same-origin keeps the API's HttpOnly SameSite=Lax session cookie usable without
 * cross-site CORS (ADR-0008). The target is fixed into the build's routes manifest:
 * set EXPERIMENTLAB_API_ORIGIN at `next build` time and rebuild to change it.
 */
function apiOrigin(): string {
  const raw = process.env.EXPERIMENTLAB_API_ORIGIN ?? "http://127.0.0.1:8000";
  const url = new URL(raw);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.pathname !== "/" ||
    url.search ||
    url.hash ||
    url.username ||
    url.password
  ) {
    throw new Error(
      "EXPERIMENTLAB_API_ORIGIN must be a bare http(s) origin, e.g. http://127.0.0.1:8000",
    );
  }
  return url.origin;
}

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  // Method sources live outside apps/web; keep them in server file traces.
  outputFileTracingRoot: join(__dirname, "../.."),
  outputFileTracingIncludes: {
    "/*/documentation/*": METHOD_DOCUMENTS.map((doc) => `../../docs/${doc.source}`),
  },
  partialPrefetching: true,
  poweredByHeader: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${apiOrigin()}/api/v1/:path*` }];
  },
};

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

export default withNextIntl(nextConfig);

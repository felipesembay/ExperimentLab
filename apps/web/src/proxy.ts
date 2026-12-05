import createMiddleware from "next-intl/middleware";
import { NextResponse, type NextRequest } from "next/server";
import { routing } from "./i18n/routing";
import { methodDocument } from "./lib/method-documents";

const negotiateLocale = createMiddleware(routing);
/** Reject unknown method paths before a streamed page can send an HTTP200 shell. */
export default function proxy(request: NextRequest) {
  const response = negotiateLocale(request);
  const parts = request.nextUrl.pathname.split("/").filter(Boolean);
  if (
    routing.locales.some((locale) => locale === parts[0]) &&
    parts[1] === "documentation" &&
    parts.length > 2
  ) {
    let slug: string | undefined;
    try {
      slug = decodeURIComponent(parts[2]);
    } catch {
      slug = undefined;
    }
    if (parts.length !== 3 || !slug || !methodDocument(slug)) {
      const url = request.nextUrl.clone();
      url.pathname = `/${parts[0]}/__missing_method_document`;
      const headers = new Headers(response.headers);
      headers.delete("x-middleware-next");
      return NextResponse.rewrite(url, { status: 404, headers });
    }
  }
  return response;
}
export const config = {
  matcher: ["/((?!api|_next|_vercel|.*\\..*).*)", "/:locale/documentation/:path*"],
};

import createMiddleware from "next-intl/middleware";

import { routing } from "./i18n/routing";

/** Locale negotiation and prefix redirects (`/` → `/en` or `/pt-BR`). */
export default createMiddleware(routing);

export const config = {
  // Skip the API rewrite (/api), Next internals and files with an extension.
  matcher: ["/((?!api|_next|_vercel|.*\\..*).*)"],
};

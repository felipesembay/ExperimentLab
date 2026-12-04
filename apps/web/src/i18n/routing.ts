import { defineRouting } from "next-intl/routing";

/** Supported UI locales. English is complete; pt-BR covers every scaffold string. */
export const routing = defineRouting({
  locales: ["en", "pt-BR"],
  defaultLocale: "en",
  localePrefix: "always",
});

export type AppLocale = (typeof routing.locales)[number];

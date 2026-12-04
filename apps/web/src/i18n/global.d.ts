import type messages from "../messages/en.json";
import type { routing } from "./routing";

// Type-safe message keys and locales for next-intl (English is the source of truth).
declare module "next-intl" {
  interface AppConfig {
    Locale: (typeof routing.locales)[number];
    Messages: typeof messages;
  }
}

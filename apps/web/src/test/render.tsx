import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactElement } from "react";

import { TooltipProvider } from "@/components/ui/tooltip";

import en from "@/messages/en.json";
import ptBR from "@/messages/pt-BR.json";

const MESSAGES = { en, "pt-BR": ptBR } as const;

/** Render with real messages and an isolated, non-retrying query client. */
export function renderWithProviders(
  ui: ReactElement,
  { locale = "en" }: { locale?: keyof typeof MESSAGES } = {},
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <NextIntlClientProvider locale={locale} messages={MESSAGES[locale]}>
      <QueryClientProvider client={client}>
        <TooltipProvider>{ui}</TooltipProvider>
      </QueryClientProvider>
    </NextIntlClientProvider>,
  );
}

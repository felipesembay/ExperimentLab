import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";
import en from "@/messages/en.json";
import pt from "@/messages/pt-BR.json";
import { apiGet } from "@/lib/api/client";
import { useDeployment } from "@/lib/api/workspace";
import { CuratedExamples } from "./curated-examples";

vi.mock("@/lib/api/client", () => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api/workspace", () => ({ useDeployment: vi.fn() }));
vi.mock("./analysis", () => ({
  RunReport: () => <div data-testid="synthetic-report" />,
}));

function show(locale: "en" | "pt-BR") {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : pt}>
        <CuratedExamples />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  );
}
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(useDeployment).mockReturnValue({
    data: { environment: "demo" },
  } as ReturnType<typeof useDeployment>);
  vi.mocked(apiGet).mockResolvedValue({
    examples: [
      {
        name: "Synthetic reference",
        run: { id: "synthetic-run", run_type: "frequentist" },
      },
    ],
  });
});
describe("read-only public examples", () => {
  it.each(["en", "pt-BR"] as const)(
    "renders the public report and educational label in %s",
    async (locale) => {
      show(locale);
      expect(await screen.findByTestId("synthetic-report")).toBeInTheDocument();
      expect(
        screen.getByText(
          locale === "en" ? en.Demo.examplesDescription : pt.Demo.examplesDescription,
        ),
      ).toBeInTheDocument();
      expect(vi.mocked(apiGet).mock.calls.map(([path]) => path)).toEqual(["/auth/demo"]);
      expect(screen.queryByRole("button")).not.toBeInTheDocument();
    },
  );
  it("does not query the demo workspace on local installations", () => {
    vi.mocked(useDeployment).mockReturnValue({
      data: { environment: "local" },
    } as ReturnType<typeof useDeployment>);
    show("en");
    expect(apiGet).not.toHaveBeenCalled();
    expect(screen.queryByTestId("synthetic-report")).not.toBeInTheDocument();
  });
});

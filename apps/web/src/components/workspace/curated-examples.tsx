"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { apiGet } from "@/lib/api/client";
import { useDeployment } from "@/lib/api/workspace";
import { ErrorState } from "@/components/feedback/error-state";
import { RunReport } from "./analysis";
import { Panel } from "./fields";

export function CuratedExamples() {
  const t = useTranslations("Demo");
  const deployment = useDeployment();
  const examples = useQuery({
    queryKey: ["api", "curatedExamples"],
    enabled: deployment.data?.environment === "demo",
    queryFn: ({ signal }) => apiGet("/auth/demo", { signal }),
    staleTime: 60000,
  });
  if (deployment.data?.environment !== "demo") return null;
  if (examples.error) return <ErrorState error={examples.error} />;
  if (!examples.data?.examples.length) return null;
  return (
    <Panel title={t("examplesTitle")}>
      <p className="text-sm text-muted-foreground">{t("examplesDescription")}</p>
      <div className="mt-4 space-y-4">
        {examples.data.examples.map((example) => (
          <details key={example.run.id} className="rounded-lg border p-4">
            <summary className="cursor-pointer font-medium">
              {t("exampleSummary", { name: example.name, type: example.run.run_type })}
            </summary>
            <div className="mt-4 min-w-0">
              <RunReport run={example.run} />
            </div>
          </details>
        ))}
      </div>
    </Panel>
  );
}

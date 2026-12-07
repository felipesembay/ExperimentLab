"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@/i18n/navigation";
import { apiGet } from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { Account } from "./account";
import { CuratedExamples } from "./curated-examples";
import { PageHeading, Panel, Pagination } from "./fields";
export function Overview() {
  const t = useTranslations("Workspace");
  const session = useSession();
  const [offset, setOffset] = useState(0);
  const experiments = useQuery({
    queryKey: ["experiments", session.data?.user?.id, offset],
    enabled: !!session.data?.authenticated,
    queryFn: ({ signal }) =>
      apiGet("/experiments", { signal, query: { limit: 20, offset } }),
  });
  return (
    <div className="space-y-6">
      <PageHeading title={t("overview")} description={t("overviewDescription")} />
      <Account />
      <CuratedExamples />
      <div className="grid gap-4 sm:grid-cols-3">
        {[
          ["/datasets", "catalog"],
          ["/experiments", "designer"],
          ["/power", "powerTitle"],
        ].map(([href, key]) => (
          <Link
            key={href}
            className="rounded-xl border bg-card p-5 font-medium text-primary underline underline-offset-4"
            href={href}
          >
            {t(key as "catalog" | "designer" | "powerTitle")}
          </Link>
        ))}
      </div>
      {session.data?.authenticated && (
        <Panel title={t("experiments")}>
          {experiments.isPending ? (
            <LoadingState />
          ) : experiments.error ? (
            <ErrorState
              error={experiments.error}
              onRetry={() => void experiments.refetch()}
            />
          ) : (
            <>
              {!experiments.data.experiments.length ? (
                <EmptyState title={t("noExperiments")} />
              ) : (
                <ul className="divide-y">
                  {experiments.data.experiments.map((e) => (
                    <li key={e.id} className="flex flex-wrap justify-between gap-3 py-3">
                      <Link
                        className="text-primary underline"
                        href={`/experiments?experiment=${e.id}`}
                      >
                        {e.name}
                      </Link>
                      <span>{t("experimentState", { status: e.status })}</span>
                    </li>
                  ))}
                </ul>
              )}
              <Pagination
                offset={offset}
                count={experiments.data.experiments.length}
                onChange={setOffset}
              />
            </>
          )}
        </Panel>
      )}
    </div>
  );
}

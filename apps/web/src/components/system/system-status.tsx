"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheckIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { ErrorState } from "@/components/feedback/error-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { systemQueries } from "@/lib/api/queries";

export function SystemStatus() {
  const t = useTranslations("Status");
  const health = useQuery(systemQueries.health());
  const version = useQuery(systemQueries.version());

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <section aria-labelledby="health-heading" className="rounded-lg border bg-card p-4">
        <h2 id="health-heading" className="mb-3 font-medium">
          {t("healthHeading")}
        </h2>
        <div className="space-y-2 text-sm">
          {health.isPending ? (
            <LoadingState label={t("loading")} lines={1} />
          ) : health.isError ? (
            <ErrorState
              error={health.error}
              onRetry={() => void health.refetch()}
              retrying={health.isFetching}
            />
          ) : (
            <p role="status" className="flex items-center gap-2">
              <CircleCheckIcon aria-hidden="true" className="size-4 text-success" />
              {t("healthy")}
            </p>
          )}
          <p className="text-xs text-muted-foreground">{t("livenessNote")}</p>
        </div>
      </section>

      <section
        aria-labelledby="version-heading"
        className="rounded-lg border bg-card p-4"
      >
        <h2 id="version-heading" className="mb-3 font-medium">
          {t("versionHeading")}
        </h2>
        {version.isPending ? (
          <LoadingState label={t("loading")} />
        ) : version.isError ? (
          <ErrorState error={version.error} />
        ) : (
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-muted-foreground">{t("apiVersion")}</dt>
            <dd className="font-mono">{version.data.api_version}</dd>
            <dt className="text-muted-foreground">{t("engineVersion")}</dt>
            <dd className="font-mono">{version.data.engine_version}</dd>
            <dt className="text-muted-foreground">{t("gitSha")}</dt>
            {version.data.git_sha ? (
              <dd className="font-mono">{version.data.git_sha}</dd>
            ) : (
              <dd className="text-muted-foreground">{t("gitShaUnknown")}</dd>
            )}
          </dl>
        )}
      </section>
    </div>
  );
}

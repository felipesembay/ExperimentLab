"use client";
import { useTranslations } from "next-intl";
import { useDeployment } from "@/lib/api/workspace";
export function DemoNotice() {
  const t = useTranslations("Demo");
  const deployment = useDeployment();
  if (deployment.data?.environment !== "demo") return null;
  return (
    <aside
      className="mb-6 space-y-2 rounded-lg border border-info bg-info-subtle p-4 text-sm"
      aria-label={t("title")}
    >
      <p className="font-semibold">{t("title")}</p>
      <p>{t("description")}</p>
      <p>
        {t("limits", {
          jobs: deployment.data.jobs_per_24h ?? 0,
          pending: deployment.data.max_pending_jobs ?? 0,
        })}
      </p>
    </aside>
  );
}

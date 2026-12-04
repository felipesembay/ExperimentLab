"use client";

import { useTranslations } from "next-intl";
import { useCallback, useMemo } from "react";

import { StatusBadge } from "@/components/feedback/status-badge";
import type { Schemas } from "@/lib/api/client";

import { ChartFrame, DataTable } from "./chart-frame";
import { EChart } from "./echart";
import { qualitySummaryOption, type QualityCounts } from "./options/quality-summary";
import type { ChartTheme } from "./theme";

/** Overall quality status, check outcome summary and the per-check table. */
export function QualityDashboard({ report }: { report: Schemas["QualityReport"] }) {
  const t = useTranslations("Charts.quality");
  const tBadge = useTranslations("Badges");
  const counts = useMemo<QualityCounts>(() => {
    const c = { pass: 0, fail: 0, skipped: 0 };
    for (const check of report.checks) c[check.status] += 1;
    return c;
  }, [report.checks]);
  const labels = useMemo(
    () => ({
      pass: tBadge("check.pass"),
      fail: tBadge("check.fail"),
      skipped: tBadge("check.skipped"),
    }),
    [tBadge],
  );
  const build = useCallback(
    (theme: ChartTheme) => qualitySummaryOption({ counts, theme, labels }),
    [counts, labels],
  );
  const status = tBadge(`quality.${report.overall_status}`);

  return (
    <ChartFrame
      title={t("title")}
      description={
        <span className="flex flex-wrap items-center gap-2">
          {t("overall")}
          <StatusBadge kind="quality" value={report.overall_status} />
        </span>
      }
      notes={
        <>
          {report.blocks_confirmatory && <p className="text-danger">{t("blocks")}</p>}
          <p>{t("engineLanguage")}</p>
        </>
      }
      table={
        <DataTable
          columns={[t("check"), t("status"), t("severity"), t("message")]}
          rows={report.checks.map((c) => [
            <span key="n" lang="en" className="flex gap-2">
              <span className="font-mono text-muted-foreground">{c.id}</span>
              <span>{c.name}</span>
            </span>,
            <StatusBadge key="s" kind="check" value={c.status} />,
            <StatusBadge key="v" kind="severity" value={c.severity} />,
            <span key="m" lang="en">
              {c.message}
            </span>,
          ])}
        />
      }
    >
      <EChart build={build} height={64} label={t("summary", { ...counts, status })} />
    </ChartFrame>
  );
}

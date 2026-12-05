"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback, useMemo, type ReactNode } from "react";

import { ChartFrame, DataTable } from "./chart-frame";
import { EChart } from "./echart";
import { createFormatter } from "./format";
import { rateByVariantOption, type VariantRate } from "./options/rate-by-variant";
import type { ChartTheme } from "./theme";

/** Conversion (or other rate) by variant on a zero-based axis. */
export function RateByVariant({
  title,
  description,
  axis,
  variants,
  level = 0.95,
  significantDigits,
}: {
  title: string;
  description?: ReactNode;
  axis: string;
  variants: readonly VariantRate[];
  /** Confidence level of supplied intervals, if any. */
  level?: number;
  significantDigits?: number;
}) {
  const t = useTranslations("Charts.rate");
  const locale = useLocale();
  const fmt = useMemo(
    () => createFormatter(locale, "percent", { digits: 1, significantDigits }),
    [locale, significantDigits],
  );
  const tableFmt = useMemo(
    () => createFormatter(locale, "percent", { digits: 2, significantDigits }),
    [locale, significantDigits],
  );
  const count = useMemo(() => createFormatter(locale, "number", { digits: 0 }), [locale]);
  const levelPct = Math.round(level * 1000) / 10;
  const hasIntervals = variants.some((v) => v.lower != null && v.upper != null);
  const labels = useMemo(
    () => ({ rate: t("rate"), interval: t("interval", { level: levelPct }) }),
    [t, levelPct],
  );
  const build = useCallback(
    (theme: ChartTheme) => rateByVariantOption({ variants, theme, fmt, axis, labels }),
    [variants, fmt, axis, labels],
  );

  return (
    <ChartFrame
      title={title}
      description={description}
      notes={hasIntervals ? undefined : <p>{t("descriptive")}</p>}
      table={
        <DataTable
          columns={[
            t("variant"),
            "n",
            t("rate"),
            ...(hasIntervals ? [labels.interval] : []),
          ]}
          rows={variants.map((v) => [
            v.label,
            count.value(v.n),
            tableFmt.value(v.rate),
            ...(hasIntervals
              ? [
                  v.lower != null && v.upper != null
                    ? `[${tableFmt.value(v.lower)}, ${tableFmt.value(v.upper)}]`
                    : "—",
                ]
              : []),
          ])}
        />
      }
    >
      <EChart
        build={build}
        height={280}
        label={t("summary", { count: variants.length, axis: `${axis} (%)` })}
      />
    </ChartFrame>
  );
}

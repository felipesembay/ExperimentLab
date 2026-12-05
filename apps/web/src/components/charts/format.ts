/**
 * Locale-aware number formatting for chart axes, labels and data tables. Pure
 * presentation: no statistics are computed here.
 */
export type ValueFormat = "percentagePoints" | "percent" | "number" | "ratio";

export interface ChartFormatter {
  /** Format a value in the chart's unit. `signed` adds +/− for differences. */
  value(v: number, opts?: { signed?: boolean }): string;
  /** Unit symbol appended to axis titles, e.g. "pp", "%". Empty for plain numbers. */
  unit: string;
}

export function createFormatter(
  locale: string,
  format: ValueFormat,
  {
    digits = 2,
    unit,
    significantDigits,
  }: { digits?: number; unit?: string; significantDigits?: number } = {},
): ChartFormatter {
  const scale = format === "percentagePoints" || format === "percent" ? 100 : 1;
  const symbol =
    unit ?? (format === "percentagePoints" ? "pp" : format === "percent" ? "%" : "");
  const base = significantDigits
    ? { maximumSignificantDigits: significantDigits }
    : { maximumFractionDigits: digits, minimumFractionDigits: digits };
  const plain = new Intl.NumberFormat(locale, base);
  const signed = new Intl.NumberFormat(locale, { ...base, signDisplay: "exceptZero" });
  return {
    unit: symbol,
    value(v, opts) {
      const text = (opts?.signed ? signed : plain).format(v * scale);
      if (!symbol) return text;
      return format === "percent" ? `${text}%` : `${text} ${symbol}`;
    },
  };
}

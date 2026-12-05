"use client";

import { useTheme } from "next-themes";
import { useEffect, useRef } from "react";

import { echarts, type ChartOption } from "./echarts";
import { readDocumentChartTheme, type ChartTheme } from "./theme";

/**
 * Thin ECharts host. The visual is exposed as one `role="img"` with a localized
 * summary; the full values live in ChartFrame's data table (text alternative).
 * Re-renders on theme change so colours always follow the design tokens.
 */
export function EChart({
  build,
  height,
  label,
}: {
  /** Pure option builder; receives the current theme's resolved colours. */
  build: (theme: ChartTheme) => ChartOption;
  height: number;
  label: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<ReturnType<typeof echarts.init> | null>(null);
  const { resolvedTheme } = useTheme();

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const instance = echarts.init(el, null, { renderer: "svg" });
    chart.current = instance;
    const observer =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(() => instance.resize());
    observer?.observe(el);
    return () => {
      observer?.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    // resolvedTheme is a dependency so colours are re-read after a theme switch.
    void resolvedTheme;
    chart.current?.setOption(build(readDocumentChartTheme()), { notMerge: true });
    // The host is the single named image; its data table is the text alternative.
    host.current?.querySelector("svg")?.setAttribute("aria-hidden", "true");
  }, [build, resolvedTheme]);

  return (
    <div ref={host} role="img" aria-label={label} className="w-full" style={{ height }} />
  );
}

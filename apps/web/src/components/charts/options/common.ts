import type { ChartTheme } from "../theme";

export const FONT_FAMILY =
  "Geist, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif";

/** Shared, deterministic base: no animation (stable snapshots, reduced motion). */
export function baseOption(theme: ChartTheme) {
  return {
    animation: false,
    backgroundColor: "transparent",
    textStyle: { color: theme.text, fontFamily: FONT_FAMILY, fontSize: 12 },
    tooltip: { confine: true },
  };
}

export function valueAxisStyle(theme: ChartTheme) {
  return {
    axisLine: { show: true, lineStyle: { color: theme.axis } },
    axisTick: { show: true, lineStyle: { color: theme.axis } },
    axisLabel: { color: theme.muted },
    splitLine: { show: true, lineStyle: { color: theme.grid, type: "dashed" as const } },
    nameTextStyle: { color: theme.muted, fontSize: 12 },
  };
}

/** Axis title with its unit, e.g. "Difference in conversion (pp)". Units are mandatory. */
export function axisTitle(title: string, unit: string): string {
  if (!title.trim()) throw new Error("Chart axes need a title");
  return unit ? `${title} (${unit})` : title;
}

/**
 * Plot area inset by `pad`, shrunk so axis labels AND axis names stay inside the
 * chart (ECharts 6 outer bounds; the deprecated containLabel ignored names).
 */
export function gridBox(pad: {
  top: number;
  right: number;
  bottom: number;
  left: number;
}) {
  return { ...pad, outerBoundsMode: "same" as const, outerBoundsContain: "all" as const };
}

/** Pad an extent so marks never sit on the frame; a zero-width extent gets ±1 unit. */
export function paddedExtent(values: number[], ratio = 0.08): [number, number] {
  const finite = values.filter(Number.isFinite);
  if (finite.length === 0) return [-1, 1];
  let min = Math.min(...finite);
  let max = Math.max(...finite);
  if (min === max) {
    const d = Math.abs(min) * 0.1 || 1;
    min -= d;
    max += d;
  }
  const pad = (max - min) * ratio;
  return [min - pad, max + pad];
}

/** ECharts HTML tooltip formatters must treat API-supplied labels as text. */
export function tooltipText(value: string): string {
  return value.replace(
    /[&<>"']/g,
    (character) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[character]!,
  );
}

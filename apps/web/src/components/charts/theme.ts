import { parseColor, toHex } from "@/lib/design/color";

/** Colours handed to ECharts, resolved from the design tokens (globals.css). */
export interface ChartTheme {
  text: string;
  muted: string;
  axis: string;
  grid: string;
  surface: string;
  /** Okabe–Ito categorical series (≥ 3:1 on background/card; tested). */
  series: readonly [string, string, string, string];
  success: string;
  warning: string;
  danger: string;
  neutral: string;
}

const TOKEN_OF: Record<Exclude<keyof ChartTheme, "series">, string> = {
  text: "foreground",
  muted: "muted-foreground",
  axis: "muted-foreground",
  grid: "border",
  surface: "card",
  success: "success",
  warning: "warning",
  danger: "danger",
  neutral: "muted-foreground",
};

/** Renderers get hex: oklch() is converted; alpha tokens fall back to `fallback`. */
function toRenderable(value: string | undefined, fallback: string): string {
  if (!value) return fallback;
  try {
    return toHex(parseColor(value));
  } catch {
    return fallback;
  }
}

/** Build a theme from a token getter (CSS variables in the browser, parsed CSS in tests). */
export function chartThemeFrom(get: (token: string) => string | undefined): ChartTheme {
  const muted = toRenderable(get("muted-foreground"), "#6b7280");
  const entries = Object.entries(TOKEN_OF).map(([key, token]) => [
    key,
    // Border tokens can carry alpha (dark mode): fall back to the opaque muted surface.
    toRenderable(
      get(token),
      key === "grid" ? toRenderable(get("muted"), muted) : "#000000",
    ),
  ]);
  return {
    ...(Object.fromEntries(entries) as Omit<ChartTheme, "series">),
    series: [1, 2, 3, 4].map((i) =>
      toRenderable(get(`chart-${i}`), muted),
    ) as unknown as [string, string, string, string],
  };
}

/**
 * Resolve any CSS colour the browser understands (the compiled CSS ships lab()
 * and hex fallbacks, not the authored oklch) to hex by painting one canvas
 * pixel. Translucent colours are composited over `under` (the card surface),
 * which is the colour actually seen.
 */
function canvasResolver(): (value: string, under?: string) => string | undefined {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  return (value, under = "#ffffff") => {
    if (!ctx || !value) return undefined;
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = under;
    ctx.fillRect(0, 0, 1, 1);
    ctx.fillStyle = "#000000";
    ctx.fillStyle = value; // ignored (stays #000000) when the value is invalid
    ctx.fillRect(0, 0, 1, 1);
    const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
    return `#${[r, g, b].map((c) => c.toString(16).padStart(2, "0")).join("")}`;
  };
}

/** Theme from the document's current CSS variables (call after the theme class applies). */
export function readDocumentChartTheme(): ChartTheme {
  const styles = getComputedStyle(document.documentElement);
  const raw = (token: string) =>
    styles.getPropertyValue(`--${token}`).trim() || undefined;
  const resolve = canvasResolver();
  const surface = resolve(raw("card") ?? "") ?? "#ffffff";
  return chartThemeFrom((token) => {
    const value = raw(token);
    return value === undefined ? undefined : resolve(value, surface);
  });
}

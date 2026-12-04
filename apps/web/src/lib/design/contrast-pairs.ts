/**
 * Token pairs that must meet WCAG 2.1 AA in both themes.
 * text: 4.5:1 (normal text, 1.4.3) · graphic: 3:1 (non-text contrast, 1.4.11).
 * Add a pair whenever a new foreground/background combination is introduced.
 */
export interface ContrastPair {
  fg: string;
  bg: string;
  kind: "text" | "graphic";
}

const SURFACES = ["background", "card"] as const;
const STATUSES = ["success", "warning", "danger", "info", "synthetic"] as const;

export const CONTRAST_PAIRS: readonly ContrastPair[] = [
  { fg: "foreground", bg: "background", kind: "text" },
  { fg: "card-foreground", bg: "card", kind: "text" },
  { fg: "popover-foreground", bg: "popover", kind: "text" },
  { fg: "primary-foreground", bg: "primary", kind: "text" },
  { fg: "secondary-foreground", bg: "secondary", kind: "text" },
  { fg: "accent-foreground", bg: "accent", kind: "text" },
  { fg: "muted-foreground", bg: "background", kind: "text" },
  { fg: "muted-foreground", bg: "card", kind: "text" },
  { fg: "muted-foreground", bg: "muted", kind: "text" },
  { fg: "primary", bg: "background", kind: "text" },
  { fg: "destructive", bg: "background", kind: "text" },
  { fg: "destructive", bg: "card", kind: "text" },
  { fg: "sidebar-foreground", bg: "sidebar", kind: "text" },
  { fg: "sidebar-foreground", bg: "sidebar-accent", kind: "text" },
  { fg: "sidebar-accent-foreground", bg: "sidebar-accent", kind: "text" },
  { fg: "sidebar-primary-foreground", bg: "sidebar-primary", kind: "text" },
  { fg: "ring", bg: "background", kind: "graphic" },
  ...STATUSES.flatMap((s) => [
    ...SURFACES.map((bg) => ({ fg: s, bg, kind: "text" as const })),
    { fg: s, bg: `${s}-subtle`, kind: "text" as const },
  ]),
  // Count labels inside quality-summary bars (card-coloured text on status fills).
  ...(["success", "danger", "muted-foreground"] as const).map((bg) => ({
    fg: "card",
    bg,
    kind: "text" as const,
  })),
  ...[1, 2, 3, 4].flatMap((i) =>
    SURFACES.map((bg) => ({ fg: `chart-${i}`, bg, kind: "graphic" as const })),
  ),
];

export const MIN_RATIO = { text: 4.5, graphic: 3 } as const;

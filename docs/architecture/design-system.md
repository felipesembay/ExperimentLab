# Design system and visual identity (T2.13)

Status: implemented 2026-12-04 · Code: `apps/web/src/app/globals.css`,
`apps/web/src/lib/design/`, `apps/web/src/components/feedback/` · Related:
[web.md](web.md), [charts.md](charts.md), NFR-07/NFR-08.

## Tokens

All colours are CSS custom properties in `globals.css` (`:root` = light,
`.dark` = dark), exposed to Tailwind through `@theme inline`:

| Group | Tokens | Notes |
|---|---|---|
| Surfaces/text | `background`, `foreground`, `card`, `popover`, `muted`, `muted-foreground`, `secondary`, `accent`, `border`, `input`, `ring`, `sidebar-*` | shadcn names; slight blue-grey tint (hue 262) |
| Brand | `primary`, `primary-foreground` | deep indigo-blue (light `oklch(0.47 0.18 262)`, dark `oklch(0.72 0.14 258)`) |
| Status | `success`, `warning`, `danger`, `info`, `synthetic` + `*-subtle` | text/icon colour + tinted surface; used by badges and states |
| Charts | `chart-1…4` | Okabe–Ito colour-blind-safe series; light: blue `#0072b2`, vermillion `#d55e00`, green `#009e73`, purple `#cc79a7`; dark: sky `#56b4e9`, orange `#e69f00`, green, purple |
| Radius | `radius` (+ derived `radius-*`) | 0.625 rem |

`synthetic` (violet) is reserved for synthetic-data labelling (FR-SIM-03).
Typography: Geist Sans/Mono self-hosted from the `geist` package (SIL OFL; no
network at build or runtime) with system fallbacks; `.tabular` enables tabular
figures for statistics. Global `:focus-visible` outline uses `ring`;
`prefers-reduced-motion` disables animations and transitions.

## WCAG 2.1 AA contrast — verified

`src/lib/design/color.test.ts` parses `globals.css`, converts every value (hex or
`oklch()`, via the OKLab matrices; verified against CSS Color 4 reference values)
to sRGB and checks each pair in `src/lib/design/contrast-pairs.ts` in **both
themes**: text ≥ 4.5:1 (SC 1.4.3) for foreground/surface pairs, muted text on
background/card/muted, primary/destructive as text, sidebar pairs, every status
colour on background/card/its subtle surface and card-coloured labels on status
fills; non-text ≥ 3:1 (SC 1.4.11) for `ring` and every chart colour on
background and card. 86 checks; a mutation (light `muted-foreground` → 0.7
lightness) made 3 fail, confirming the test bites. Add a pair whenever a new
combination is introduced.

Not covered: translucent tokens (`border`/`input` in dark mode) — their contrast
depends on the layer below; input-boundary contrast is to be checked with axe in
a real browser (T2.19). Upstream shadcn component states (hover/disabled) are not
enumerated.

## State components (`src/components/feedback/`)

| Component | Contract |
|---|---|
| `LoadingState` | `role="status"`, `aria-busy`, localized sr-only label, skeleton lines |
| `EmptyState` | title + why + optional next action; never a blank area |
| `ErrorState` / `ErrorMessage` | `role="alert"`; RFC 9457 detail + request ID, `unavailable` / `network` / `invalid_response` messages; optional retry (disabled while retrying) |
| `StatusBadge` | quality (`valid`/`warning`/`invalid`/`insufficient_information`), check (`pass`/`fail`/`skipped`), severity, `synthetic`, `exploratory`, `confirmatory`; tone + icon + text, never colour alone; keys typed from the OpenAPI enums |
| `GlossaryHint` | educational hint: info button → popover (click/keyboard/touch; Escape closes) with a plain-language definition |

The glossary (`Glossary.*` messages: p-value, adjusted p-value, confidence
interval, α, power, MDE, practical significance, SRM, guardrail, synthetic,
exploratory) follows docs/statistics/interpretation-rules.md. `glossary.test.ts`
applies the engine's forbidden-phrase patterns (plus "poder observado") to
**every** message in both locales and checks that the CI definition pairs it
with the point estimate and that power is described as prospective.

## Accessibility tests

`src/test/axe.ts` runs axe-core (WCAG 2.0/2.1 A+AA rules) on rendered
components: shell, status page, all state components, badges, glossary hint and
all charts. jsdom has no layout, so axe's `color-contrast` is disabled there (the
token test covers it). Verified the helper fails on an unlabeled button and an
image without `alt`. Full-page axe in a real browser belongs to T2.19 (Playwright).

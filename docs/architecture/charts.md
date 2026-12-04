# Chart library (T2.14)

Status: implemented 2026-12-04 · Decision: [ADR-0006](../decisions/ADR-0006-charting-library.md)
· Code: `apps/web/src/components/charts/` · Related: [design-system.md](design-system.md).

## Architecture

- `echarts.ts` registers only the needed ECharts 6 modules (bar, line, scatter,
  custom; grid, tooltip, legend, markLine, markArea; **SVG renderer**). No
  `echarts-for-react`: `echart.tsx` is a ~50-line host (init, ResizeObserver,
  dispose, re-render on theme change).
- `options/*.ts` are **pure option builders** (data + theme + formatter + labels →
  option). All statistical-display rules live and are tested here.
- `theme.ts` resolves design tokens to hex. In the browser it paints the computed
  CSS value on a 1-px canvas: the compiled CSS contains `lab()`/hex fallbacks,
  not the authored `oklch()` (found in browser smoke; the first implementation
  silently fell back to black text). Translucent tokens are composited over the
  card surface. Tests build the theme from `globals.css` directly.
- `format.ts`: locale-aware `Intl.NumberFormat` (pp, %, ratio, number; signed for
  differences). Presentation only: **charts compute no statistics**; estimates,
  intervals and curves come from the engine via the API.
- `chart-frame.tsx`: `<figure>`/`<figcaption>`, chart as one `role="img"` with a
  localized summary, notes, and a `<details>` data table with every value
  (WCAG 1.1.1 text alternative).

## Components and rules

| Component | Input (API source) | Rules enforced |
|---|---|---|
| `IntervalPlot` (CI plot, 1 row; forest plot, n rows) | estimate + CI (`AnalysisResult.lift.*`, `confidence_interval`) | value axis always contains the null value (0 or 1 for ratios), every finite bound and ±MDE; CI drawn for every estimate; unbounded side runs to the edge **without a cap**; not-estimable rows listed in the table, not plotted; "pointwise" note for several comparisons |
| `PowerCurve` | `CurveResult.points` | power axis fixed to [0, 1]; values outside rejected; target-power and design references; "prospective, never from observed results" note |
| `RateByVariant` (conversion by variant) | arm rates (successes/n) + optional engine intervals | rate axis starts at 0 (bars encode length); top chosen from bars and intervals so no bound is cut; one colour for all arms; note when no interval was supplied |
| `QualityDashboard` | `QualityReport` | overall status badge, stacked pass/fail/skipped bar with counts, per-check table with status/severity badges; "blocks confirmatory" note; engine text marked `lang="en"` |

Common: explicit units (axis title = title + unit, empty title throws), no
animation, Okabe–Ito palette (≥ 3:1, tested), ECharts 6 `outerBoundsContain:
'all'` so axis names are never clipped, padded non-round extents hide their edge
labels.

## Tests

- `options/options.test.ts` (node): rule assertions above + **visual snapshots**:
  each chart rendered server-side to SVG with ECharts SSR, light and dark
  (10 files in `options/__snapshots__/`, synthetic illustration values). CI fails
  on any visual change; update intentionally with `pnpm exec vitest run -u` and
  review the SVG diff.
- `charts.test.tsx` (jsdom): summaries, data tables, notes, empty state, EN/pt-BR
  formatting, axe. The ECharts host is mocked there (no layout in jsdom).
- Browser smoke (2026-12-04, temporary local page, removed): all charts rendered
  in Chrome in both themes after the colour-resolution fix.

## Limitations / next

Charts are not yet used by pages (T2.15–T2.17 wire them to API data). Bayesian
densities, sequential boundaries and Qini curves arrive with their phases.
Keyboard exploration of individual points is not provided; the data table is the
accessible path.

## Review (2026-12-04)

Custom HTML tooltip formatters escape comparison/variant labels, translated
labels and custom units before interpolating them into markup. Regression tests
use synthetic HTML payloads and preserve the trusted line-break separators.
Verified 198 web tests and ten unchanged SVG snapshots; production build and
browser shell smoke passed. Product-page integration remains T2.15–T2.17.

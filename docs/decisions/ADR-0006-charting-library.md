# ADR-0006 — Apache ECharts for charts

Status: Accepted (2026-12-03) · Date: 2026-12-03

## Context
Need CI/forest plots, posterior densities, power curves, Qini curves, sequential boundaries, histograms; dark/light themes; good performance; accessibility (aria descriptions).

## Options
- **Plotly.js**: scientific defaults, error bars, Python parity. Full bundle ≈ several MB (partial bundles possible); theming less flexible.
- **Apache ECharts**: tree-shakable, canvas/SVG renderers, strong theming, `aria` module for descriptions, good with large series. Error bars/forest plots require custom series (small effort).
- Recharts/visx: lighter but more manual work for statistical charts.

## Decision
Apache ECharts (via `echarts-for-react` or thin wrapper), with a shared `charts/` component library (ConfidenceIntervalPlot, ForestPlot, PowerCurve, DensityPlot…). Rules: zero-based axes for rates where differences would be exaggerated, explicit units, CI always shown with point estimates, colour-blind-safe palette.

## Implementation (T2.14, 2026-12-04)
ECharts 6 with a thin in-house host instead of `echarts-for-react` (one fewer
dependency), SVG renderer, pure option builders with rule tests and SSR SVG
snapshots. Colour-blind-safe palette: Okabe–Ito. See
[charts.md](../architecture/charts.md).

## Consequences
+ Smaller bundles, consistent theming. − Custom series for some statistical plots (budgeted in Phase 2 task T2.14).

# ExperimentLab UX comparison prototype

Requested 2026-12-07. Owner chose light surfaces, restrained blue and a guided
workflow. This standalone, offline prototype compares information architecture
before changing the production Next.js frontend. No real login, data upload,
analysis, API connection or persistence occurs. Existing Phase 3 changes preserved.

Run from the repository root:

```sh
python3 -m http.server 13100 --bind 127.0.0.1 --directory docs/prototypes/ux-review
```

Open http://127.0.0.1:13100. The initial screen has no sidebar. Enter the workspace
preview or explicitly open the read-only example. Navigate the dashboard, experiment
stages and synthetic report; log out to return to the entry screen. All product
copy is pt-BR for this comparison. This is a disposable visual interaction, not an
authentication or authorization implementation. Disabled credentials are illustrative;
never enter actual credentials. The example is explicitly synthetic everywhere.

Numerical report values come from the tracked, validated `binary` fixture in
`apps/web/src/test/synthetic-analysis.json`: control 20/100, treatment 30/100,
difference 0.10, Wald 95% CI [-0.01921995485894243,0.21921995485894238], raw
p=0.10247043485974941. They are illustrative synthetic evidence, with an
inconclusive result, no practical threshold and no rollout recommendation.
No performance or business metrics are fabricated.

Production implementation will retain EN/pt-BR messages, accessible components,
server-side session checks and existing PostgreSQL/API/worker contracts. These
prototype styles and simulated state are not a substitute for those controls.
A separate Lovable comparison can use the brief in docs/architecture/ux-review.md.

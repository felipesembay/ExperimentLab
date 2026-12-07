# UX review and comparison — 2026-12-07

Owner requested a clearer frontend and a Lovable comparison before continuing the
statistical backlog. Chosen direction: **light surfaces, restrained blue, guided
workflow**. This is an additional UX review; T3.0/T3.1 working-tree changes are
preserved. It does not claim a completed production frontend redesign.

## Current findings

- `AppShell` always renders `AppSidebar`; `NAV_GROUPS` exposes eleven parallel
  destinations without consulting session state. `Overview` embeds `Account`
  alongside product tools/examples. The entry screen consequently looks like an
  authenticated workspace before login. This is an information-architecture issue;
  sidebar visibility is not an authorization control.
- Run reports use a mix of localized labels and unlocalized engine output:
  `RunReport` deliberately renders output warnings with `lang="en"`, and
  `ComparisonResult` displays engine warnings/limitations and technical IDs.
  The API generates interpretation in `request.locale`; saved results retain
  that locale. Changing the page locale does not translate historical prose.
- Quality, analysis and history require users to repeatedly select related
  experiment/plan/dataset/mapping identifiers on separate pages. The interface
  exposes the implementation structure ahead of the user's next action.

## Proposed experience

1. **Before login:** focused entry page; no product sidebar. A clearly separate
   action explicitly opens a synthetic read-only demonstration. No unavailable
   create-account CTA. Preserve real deployment capability checks.
2. **Workspace:** three primary destinations — Home, Experiments, Data. Place
   prospective power and simulation under supporting tools; documentation and
   preferences are secondary. Move system status out of the main product journey.
3. **Within an experiment:** Plan → Data → Validate → Results. Retain selected
   context across steps and show the next valid action. Advanced controls remain
   available in context rather than separate technical forms.
4. **Results:** quality/confirmation limitations first, then effect/uncertainty,
   plain-language conclusion and appropriate next steps. Put p-values, method,
   assumptions and reproducibility below, with complete expandable details.
   No simplification may turn non-significance into no effect or authorize ship.
5. **Localization:** pt-BR throughout product-facing reports when selected, using
   message keys, locale-aware numbers and verified deterministic templates.
   Preserve original immutable numerical results/JSON/provenance. Translate known
   semantic diagnostics, not arbitrary strings or method outputs with a generic
   replace operation. Legacy prose needs a defined presentation contract and
   traceable translation; do not silently overwrite saved historical results.
6. **Access:** authenticated route guards and server/API ownership checks remain
   required. Hiding links alone does not protect routes. Demo is explicitly
   read-only; normal login must never silently become a shared demo identity.

## Comparison artifact

Standalone prototype: [index.html](../prototypes/ux-review/index.html), with
[run instructions](../prototypes/ux-review/README.md). It serves only local static
assets and has no real authentication, upload, calculation or persistence.
All visible numerical output is from the tracked synthetic binary fixture:
20/100 vs 30/100, difference 10 pp, Wald 95% CI [-1.9219955,21.9219955] pp,
p=0.10247043485974941. It is inconclusive, exploratory, and makes no ship claim.
Desktop/mobile captures and browser evidence are private `.local/ux-review/`.

Acceptance: no guest sidebar; explicit demo; clear entry/exit; navigable four-stage
experiment; pt-BR results; responsive desktop/mobile without horizontal overflow;
keyboard/dialog navigation; exact fixture numbers; real-browser axe WCAG A/AA;
no outbound requests or credential collection; no production API/UI/engine changes.

## Lovable comparison brief

Lovable was found as an available integration but was not connected at the time
of preparation. Connection is required before creating a project there. Do not
claim this local prototype was built in Lovable. Official integration reference:
https://docs.lovable.dev/tips-tricks/chatgpt-app (checked 2026-12-07).
Do not enable subscriptions, paid resources, databases, auth providers, production
connections or GitHub sync for a visual comparison. Sending a build prompt uses
Lovable credits; use only already available free capacity.

Use this standalone brief once connected; no account secrets or private data:

> Build a frontend-only interactive comparison prototype for ExperimentLab, a
> platform for controlled experiments. All product-facing copy must be natural
> Brazilian Portuguese. Use a light, calm, professional interface, restrained blue,
> strong typographic hierarchy, generous spacing and accessible contrast. Avoid
> generic feature-card dashboards and exaggerated gradients. Before login show a
> dedicated entry screen, no sidebar, and an explicit separate read-only synthetic
> demo action. Do not collect real passwords; label simulated authentication.
> After entering show Home, Experiments and Data as the main navigation; power
> planning/simulation under secondary tools and help/preferences in the footer.
> Organize each experiment into Planejar → Dados → Validar → Resultados. Preserve
> selected context; show one primary next action. Design the home screen, entry,
> four-stage experiment and mobile layouts. Report results in pt-BR: conclusion,
> estimate and 95% CI first; technical details expandable. Use only this validated
> synthetic binary example: control 20/100, treatment 30/100, difference 0.10,
> Wald 95% CI [-0.01921995485894243,0.21921995485894238], raw p=0.10247043485974941.
> Display “dados sintéticos”, “análise exploratória” and an inconclusive conclusion;
> never claim the variant won, no effect exists or rollout is recommended. No
> real quality-check pass, calculated sample size or business metric may be
> invented. All actions are simulated. No backend, database, real authentication,
> external API, payment, deployment or repository connection. Make navigation,
> forms, demo entry, logout and responsive menus interactive and keyboard usable.
> Do not alter or replace the existing ExperimentLab repository.

## Production follow-up

Review this comparison with the owner before selecting the visual direction.
Implement the chosen design incrementally in the existing Next.js application:
authenticated shell/entry, experiment context/navigation, localized reports, then
full EN/pt-BR/a11y/API/browser regression. Keep engine work and existing result
contracts intact. A new auth provider or backend rewrite is not part of this UX
request. Record actual checks and chosen direction in HANDOFF/TASKS.

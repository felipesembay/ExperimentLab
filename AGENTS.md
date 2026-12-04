# Instructions for AI Development Agents

Applies to any agent (Claude Code, Codex, Antigravity, others). The repository — not chat history — is the source of truth.

## Start of every session
1. Read PROJECT_STATE.md and HANDOFF.md.
2. Read the task in TASKS.md and the documents it references (PROJECT_SPEC.md, relevant docs/statistics/*.md, ADRs).
3. Check dependencies of the task are `DONE`. If not, stop and report.

## Working method (per task)
Plan → define/confirm acceptance criteria → implement incrementally → run tests → review statistical and software quality → fix → update docs → update HANDOFF.md, PROJECT_STATE.md, TASKS.md status, CHANGELOG.md.

## Non-negotiable rules
- **Statistical correctness first.** No method without a spec in docs/statistics/ (theory, assumptions, limitations, references, tests). Validation tolerances come from docs/statistics/validation-protocol.md and must not be relaxed to make tests pass.
- Never invent results, metrics, benchmarks or references. References must be verified (docs/references.md).
- Never present synthetic data as real. Label `synthetic` everywhere.
- Do not interpret p-values as P(H₀), non-significance as no effect, or posterior probability as a p-value. Follow docs/statistics/interpretation-rules.md.
- No automatic test selection from normality tests. No observed power.
- Engine (`packages/core`) must not import web/DB frameworks (import-linter enforces).
- Do not add dependencies without justification; heavy libs go into extras (ADR-0003/0010).
- Do not create folders/packages/pages before the phase that implements them (ADR-0001). No empty UI pages.
- Do not commit raw data, secrets, or `.env`. Use `.env.example`.
- No destructive commands, remote pushes, deployments, paid services or infrastructure changes without explicit owner authorization.
- Do not mask errors or skip tests to get green CI. Do not change unrelated functionality.
- A task is `DONE` only with evidence: tests passing (command + result recorded in HANDOFF.md).

## Blockers
Document in HANDOFF.md: problem, probable cause, evidence, alternatives, recommendation. Set task to `BLOCKED`.

## Context running out
Update HANDOFF.md and PROJECT_STATE.md first.

## Conventions
- Language: code, docs and UI in English; UI translations in pt-BR via i18n.
- Python 3.12, uv, ruff, mypy strict (core), pytest + hypothesis. Commits: Conventional Commits.
- Frontend: Node 22, pnpm, TypeScript strict, eslint/prettier.
- Results use the `AnalysisResult` contract (PROJECT_SPEC §6.4); never return bare numbers from public engine APIs.

# ADR-0008 — Authentication approach

Status: Accepted — recommendation approved by owner 2026-12-03 (provider terms re-checked at T2.20) · Date: 2026-12-03

## Context
Need per-user isolation for uploads and experiments, a public read-only demo, and no recurring cost. Frontend (Vercel) and API (other host) are on different origins.

## Options
| Option | Pros | Cons |
|---|---|---|
| **A. Backend-owned auth** (FastAPI, argon2id, server-side sessions in Postgres, HttpOnly cookie; API behind same-site domain or token for cross-origin) | No vendor; fully testable; demonstrates security engineering | We own password reset/email flows (can defer: no email in MVP, admin reset) |
| B. Auth.js in Next.js + JWT verified by API | OAuth providers (GitHub/Google) easily | Two places of truth; JWT secret sharing; more moving parts |
| C. Managed (Clerk/Auth0 free tiers) | Fast, polished | Vendor lock-in, free-tier limits, third party holds user data |

## Recommendation
Option A with optional GitHub OAuth later. Demo visitors use an anonymous **read-only demo workspace** (no account) for curated datasets; account required for uploads. Cross-origin handled by serving the API under a subdomain of the same site where possible, otherwise short-lived bearer tokens stored in memory + refresh cookie.

## Consequences
More code to own; offset by tests (cross-user access, session fixation, CSRF).

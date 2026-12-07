# ADR-0007 — Backend hosting for the public demo

Status: Accepted — recommendation approved by owner 2026-12-03 (provider terms re-checked at T2.20) · Date: 2026-12-03

## Context
Frontend goes to Vercel Hobby (free, non-commercial). The FastAPI API + worker need a container host. Requirements: US$ 0 baseline, ≥ 1 GB RAM preferred (pandas/statsmodels), tolerable cold starts, Docker support. Free-tier terms change frequently: **all limits below must be re-checked on the provider pages at decision time**.

## Options (as understood on 2026-12-03, to verify)
| Option | Notes |
|---|---|
| Hugging Face Spaces (Docker) | Free CPU tier with generous RAM; sleeps when idle; good visibility for data-science portfolios; public by default |
| Google Cloud Run | Request-based free tier; scales to zero; needs billing account (card) even within free tier |
| Render (free web service) | Simple; sleeps after inactivity; small RAM on free tier |
| Koyeb / others | Small free instances; terms vary |
| Vercel Functions (Python) | Possible for light endpoints, but the brief requires heavy processing outside frontend serverless; worker model does not fit |

## Recommendation
Hugging Face Spaces (Docker) for API + worker in one container, Neon free for Postgres, Cloudflare R2 free tier (or HF dataset repo) for Parquet. Fallback: Cloud Run if a card-backed billing account with budget alerts is acceptable.

## Consequences
Cold starts documented in README; demo runs in "demo mode" (curated datasets, limited uploads).

## T2.20 provider recheck (2026-12-04)

Owner authorized Render Free + Neon Free without adding a payment method, after
reviewing the current Hugging Face subscription requirement for new Docker Spaces.
Vercel Hobby, Render Hobby/no card and Neon free_v3 were confirmed. Combined API/
worker resource probe passed512MiB/0.1CPU with100k synthetic rows; actual deployed
analysis and restart/session/result/private-S3 persistence smoke passed. Neon
Oregon holds PostgreSQL; a separate Free Ohio project supplies supported S3.
No paid resources activated. The public URL is https://experimentlab-six.vercel.app. This is a
provider substitution, with no change to the single engine/job architecture.
Current terms, sources and operational checks: [deployment.md](../architecture/deployment.md).
No paid HF subscription, Cloud Run billing or R2 subscription is authorized.

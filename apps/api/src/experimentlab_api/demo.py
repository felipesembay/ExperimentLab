"""Public-demo admission and authenticated frontend transport (no statistical methods)."""

import hmac
import ipaddress

import sqlalchemy as sa
from fastapi import Request
from sqlalchemy.engine import Connection

from experimentlab_api.auth.service import AuthError
from experimentlab_api.db import schema as s
from experimentlab_api.settings import Settings

# A fixed transaction lock serializes only demo admission, never numerical work.
DEMO_ADMISSION_LOCK = 0x45585044454D4F


def transport(request: Request, config: Settings) -> None:
    if config.env != "demo" or request.url.path == "/api/v1/health":
        return
    if config.proxy_secret is None:
        raise AuthError(503)
    supplied = request.headers.get("x-experimentlab-proxy-key", "")
    if not hmac.compare_digest(supplied.encode(), config.proxy_secret.get_secret_value().encode()):
        raise AuthError(403)
    try:
        client = str(ipaddress.ip_address(request.headers.get("x-experimentlab-client-ip", "")))
    except ValueError:
        raise AuthError(403) from None
    request.scope["client"] = (client, 0)
    request.scope["scheme"] = "https"


def admission(request: Request, config: Settings) -> None:
    if config.env != "demo":
        return
    if request.method == "POST" and request.url.path == "/api/v1/auth/register":
        raise AuthError(403)  # Identities are provisioned by the operator.
    if request.method == "POST" and request.url.path == "/api/v1/datasets/uploads":
        raise AuthError(403)  # Public uploads require a separate lifecycle policy.


def job_budget(db: Connection) -> None:
    config = Settings()
    if config.env != "demo":
        return
    db.execute(sa.text("SELECT pg_advisory_xact_lock(:key)"), {"key": DEMO_ADMISSION_LOCK})
    pending = db.execute(
        sa.select(sa.func.count())
        .select_from(s.jobs)
        .where(s.jobs.c.status.in_(("queued", "running")))
    ).scalar_one()
    recent = db.execute(
        sa.select(sa.func.count())
        .select_from(s.jobs)
        .where(s.jobs.c.created_at >= sa.func.now() - sa.literal_column("interval '24 hours'"))
    ).scalar_one()
    if pending >= config.demo_max_pending_jobs or recent >= config.demo_jobs_per_24h:
        raise AuthError(429)


def analysis_workload(rows: int, resamples: list[int]) -> None:
    if Settings().env == "demo" and (rows > 100000 or any(n > 2000 for n in resamples)):
        raise AuthError(413)


def simulation_workload(replications: int, units: int) -> None:
    if Settings().env == "demo" and (replications > 1000 or units * replications > 1000000):
        raise AuthError(413)

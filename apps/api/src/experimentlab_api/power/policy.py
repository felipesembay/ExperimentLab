"""Explicit pure-computation allowlist; no persistence or business mutations."""

POWER_PATHS = frozenset(
    f"/api/v1/power/{name}"
    for name in ("two-proportions", "two-means", "multi-arm", "curve", "duration")
)

"""Multiple-comparison corrections within a declared family of hypotheses.

- Bonferroni, Holm: control the family-wise error rate (any dependence).
- Benjamini–Hochberg: controls the false discovery rate under independence or
  positive regression dependence (PRDS).
"""

from collections.abc import Sequence

import numpy as np

from experimentlab.contracts import MultipleComparisonResult
from experimentlab.stats._common import validate_alpha

_ERROR_RATE = {"bonferroni": "FWER", "holm": "FWER", "bh": "FDR"}


def adjust_p_values(
    p_values: Sequence[float],
    method: str = "holm",
    *,
    alpha: float = 0.05,
    labels: Sequence[str] | None = None,
) -> MultipleComparisonResult:
    """Adjusted p-values and rejection decisions at level ``alpha``."""
    validate_alpha(alpha)
    method = method.lower()
    if method not in _ERROR_RATE:
        raise ValueError(f"unknown method {method!r}; use bonferroni, holm or bh")
    p = np.asarray(p_values, dtype=float)
    if p.ndim != 1 or p.size == 0:
        raise ValueError("p_values must be a non-empty 1-D sequence")
    if np.any((p < 0) | (p > 1)) or np.any(np.isnan(p)):
        raise ValueError("p_values must be in [0, 1]")
    m = p.size
    if labels is None:
        labels = [f"H{i + 1}" for i in range(m)]
    if len(labels) != m:
        raise ValueError("labels must match p_values")
    if method == "bonferroni":
        adj = np.minimum(p * m, 1.0)
    elif method == "holm":
        order = np.argsort(p, kind="stable")
        stepped = np.maximum.accumulate((m - np.arange(m)) * p[order])
        adj = np.empty(m)
        adj[order] = np.minimum(stepped, 1.0)
    else:  # Benjamini–Hochberg step-up
        order = np.argsort(p, kind="stable")
        ranked = p[order] * m / np.arange(1, m + 1)
        stepped = np.minimum.accumulate(ranked[::-1])[::-1]
        adj = np.empty(m)
        adj[order] = np.minimum(stepped, 1.0)
    return MultipleComparisonResult(
        method=method,
        alpha=alpha,
        error_rate=_ERROR_RATE[method],
        labels=tuple(labels),
        p_values=tuple(float(v) for v in p),
        adjusted_p_values=tuple(float(v) for v in adj),
        reject=tuple(bool(v) for v in adj <= alpha),
    )

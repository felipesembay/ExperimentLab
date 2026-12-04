"""Input handling for unit-level continuous outcomes."""

import numpy as np
from numpy.typing import ArrayLike, NDArray


def clean_sample(values: ArrayLike, name: str, min_n: int = 2) -> tuple[NDArray[np.float64], int]:
    """Return finite values as float64 and the number of dropped missing values."""
    arr = np.asarray(values, dtype=float).ravel()
    finite = np.isfinite(arr)
    n_inf = int(np.isinf(arr).sum())
    if n_inf:
        raise ValueError(f"{name}: contains infinite values")
    out = arr[finite]
    if out.size < min_n:
        raise ValueError(f"{name}: needs at least {min_n} non-missing values, got {out.size}")
    return out, int(arr.size - out.size)

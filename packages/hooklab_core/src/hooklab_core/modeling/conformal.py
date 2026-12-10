"""Split conformal prediction (spec D7): a symmetric interval from calibration residuals.

With ``n`` exchangeable calibration residuals, the ``ceil((n + 1)(1 - alpha))``-th smallest
gives at least ``1 - alpha`` marginal coverage on new data. Coverage is reported on test, never
assumed.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike


def conformal_halfwidth(residuals: ArrayLike, *, alpha: float = 0.1) -> float:
    r = np.sort(np.abs(np.asarray(residuals, dtype=np.float64)))
    n = len(r)
    k = math.ceil((n + 1) * (1 - alpha))
    if k > n:
        return math.inf  # too few points to promise the coverage
    return float(r[k - 1])


def coverage(y: ArrayLike, p: ArrayLike, halfwidth: float) -> float:
    a = np.asarray(y, dtype=np.float64)
    b = np.asarray(p, dtype=np.float64)
    return float(np.mean(np.abs(a - b) <= halfwidth))

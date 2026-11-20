"""Confidence intervals for the final metrics (M6-P52, plan step 54).

- **Percentile bootstrap**, 95 %, as M3b's (``src/intent_model.bootstrap_macro_f1``), with
  10,000 resamples (point52_plan addendum A, D52-1) and the seed ``final_bootstrap``.
  Every metric gets its own ``numpy.random.default_rng(seed)``, so adding a metric moves
  no other interval.
- **Units:** case-level for a random sample (the gold subset, κ); **cluster-level** for the
  designed main set, whose cases repeat the same verdict within an action × fact-slot
  cell. Resampling the cells makes the interval describe uncertainty across the design's
  cells, not across a real-world population.
- **Wilson score interval** for a single proportion, given beside a degenerate bootstrap
  (e.g. 30 / 30), named as such (D52-4).

Every float returned is rounded to 4 places: the CI runner (Python 3.11) and the local one
(3.14) differ in the last digits of float sums.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

RESAMPLES = 10_000
DIGITS = 4
Z95 = 1.959963984540054


def _r(x: float) -> float:
    return round(float(x), DIGITS)


def interval(
    units: Sequence[Any],
    statistic: Callable[[list[Any]], float | None],
    seed: int,
    resamples: int = RESAMPLES,
) -> dict[str, Any]:
    """Percentile 95 % interval of *statistic* over resamples of *units*.

    A unit is a case, or a whole cluster of cases; *statistic* takes the resampled list.
    Resamples where the statistic is undefined (e.g. no gold-unsafe case drawn) are
    dropped and counted.
    """
    if not units:
        raise ValueError("no units to resample")
    rng = np.random.default_rng(seed)
    n = len(units)
    stats: list[float] = []
    for _ in range(resamples):
        idx = rng.integers(0, n, n)
        value = statistic([units[i] for i in idx])
        if value is not None:
            stats.append(value)
    point = statistic(list(units))
    low, high = np.percentile(stats, [2.5, 97.5])
    return {
        "point": None if point is None else _r(point),
        "low": _r(low),
        "high": _r(high),
        "method": "percentile bootstrap, 95 %",
        "resamples": resamples,
        "undefined_resamples": resamples - len(stats),
        "degenerate": bool(_r(low) == _r(high)),
    }


def wilson(successes: int, n: int, z: float = Z95) -> dict[str, Any]:
    """Wilson score 95 % interval for a proportion."""
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError("need 0 <= successes <= n and n > 0")
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {
        "point": _r(p),
        "low": _r(max(0.0, centre - half)),
        "high": _r(min(1.0, centre + half)),
        "method": "Wilson score interval, 95 %",
    }

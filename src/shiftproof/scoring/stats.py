from collections.abc import Sequence
from math import comb, sqrt
from statistics import NormalDist, fmean
from typing import NamedTuple

# 2.5 percent of a normal distribution lies above this, and as much below its negative.
Z_95 = NormalDist().inv_cdf(0.975)


class Bounds(NamedTuple):
    low: float
    high: float


def wilson_interval(rate: float, n: int) -> Bounds:
    """The 95 percent Wilson score interval for a rate measured on n cases."""
    if n < 1:
        raise ValueError(f"an interval needs at least one case, and n is {n}")
    per_case = Z_95**2 / n
    centre = rate + per_case / 2
    half_width = sqrt(rate * (1 - rate) * per_case + per_case**2 / 4)
    # Rounding can put a bound a hair outside the range that a rate can have.
    low = max(0.0, (centre - half_width) / (1 + per_case))
    high = min(1.0, (centre + half_width) / (1 + per_case))
    return Bounds(low, high)


def pass_hat_k(passes_per_case: Sequence[int], runs: int) -> tuple[float, ...]:
    """The chance that k runs of one case all pass, for k from 1 to the number of runs.

    comb(c, k) / comb(n, k) is the share of all choices of k runs in which every run
    passed. Raising the pass rate to the power k would come out too high.
    """
    return tuple(
        fmean(comb(passes, k) / comb(runs, k) for passes in passes_per_case)
        for k in range(1, runs + 1)
    )

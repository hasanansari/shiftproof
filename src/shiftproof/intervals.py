from collections.abc import Iterable
from datetime import datetime, timedelta
from operator import attrgetter

from shiftproof.model import FrozenModel, Instant, Shift


class Interval(FrozenModel):
    start: Instant
    end: Instant


def working_interval(shift: Shift) -> Interval:
    # A shift says how long its unpaid break is but not when it falls, so no part of
    # the shift can be counted as free.
    return Interval(start=shift.start, end=shift.end)


def window_from(start: Instant, length: timedelta) -> Interval:
    return Interval(start=start, end=start + length)


def _clamp(moment: datetime, window: Interval) -> datetime:
    return max(window.start, min(moment, window.end))


def clip(interval: Interval, window: Interval) -> Interval:
    """An interval that misses the window comes back empty, at the nearer edge."""
    return Interval(
        start=_clamp(interval.start, window), end=_clamp(interval.end, window)
    )


def longest_free_stretch(window: Interval, busy: Iterable[Interval]) -> timedelta:
    clipped = (clip(interval, window) for interval in busy)
    longest, free_from = timedelta(), window.start
    for interval in sorted(clipped, key=attrgetter("start")):
        longest = max(longest, interval.start - free_from)
        free_from = max(free_from, interval.end)
    return max(longest, window.end - free_from)

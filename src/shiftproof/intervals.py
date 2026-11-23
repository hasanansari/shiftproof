from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from operator import attrgetter
from typing import Protocol, TypeVar

from shiftproof.model import FrozenModel, Instant, Shift


class Interval(FrozenModel):
    start: Instant
    end: Instant

    def length(self) -> timedelta:
        return self.end - self.start


class Spanning(Protocol):
    @property
    def span(self) -> Interval: ...


SpanningT = TypeVar("SpanningT", bound=Spanning)


# These stand for "no limit" and lie outside any rota.
_BEGINNING = datetime.min.replace(tzinfo=UTC)
_END = datetime.max.replace(tzinfo=UTC)


def working_interval(shift: Shift) -> Interval:
    # A shift says how long its unpaid break is but not when it falls, so no part of
    # the shift can be counted as free.
    return Interval(start=shift.start, end=shift.end)


def unpaid_break(shift: Shift) -> timedelta:
    return timedelta(minutes=shift.unpaid_break_minutes)


def working_time(shift: Shift) -> timedelta:
    return shift.end - shift.start - unpaid_break(shift)


def window_from(start: Instant, length: timedelta) -> Interval:
    return Interval(start=start, end=start + length)


def _clamp(moment: datetime, window: Interval) -> datetime:
    return max(window.start, min(moment, window.end))


def clip(interval: Interval, window: Interval) -> Interval:
    """An interval that misses the window comes back empty, at the nearer edge."""
    if contains(window, interval):
        return interval
    return Interval(
        start=_clamp(interval.start, window), end=_clamp(interval.end, window)
    )


def longest_free_stretch(window: Interval, busy: Iterable[Interval]) -> timedelta:
    # Clipping validates a new interval, and most of a long rota is outside the window.
    clipped = (clip(interval, window) for interval in busy if overlap(interval, window))
    longest, free_from = timedelta(), window.start
    for interval in sorted(clipped, key=attrgetter("start")):
        longest = max(longest, interval.start - free_from)
        free_from = max(free_from, interval.end)
    return max(longest, window.end - free_from)


def free_stretches(ordered: Sequence[Shift]) -> list[Interval]:
    """The free time around shifts given in order of start, none of it clipped.

    The first stretch has no beginning and the last has no end.
    """
    starts = [_BEGINNING, *(shift.end for shift in ordered)]
    ends = [*(shift.start for shift in ordered), _END]
    pairs = zip(starts, ends, strict=True)
    return [Interval(start=start, end=end) for start, end in pairs]


def contains(outer: Interval, inner: Interval) -> bool:
    return outer.start <= inner.start and inner.end <= outer.end


def overlap(first: Interval, second: Interval) -> bool:
    """Intervals that only touch do not overlap."""
    return first.start < second.end and second.start < first.end


def merge_overlapping(ordered: Iterable[SpanningT]) -> list[list[SpanningT]]:
    """Groups items given in order of start, each overlapping the one before it."""
    groups: list[list[SpanningT]] = []
    for item in ordered:
        if groups and overlap(groups[-1][-1].span, item.span):
            groups[-1].append(item)
        else:
            groups.append([item])
    return groups

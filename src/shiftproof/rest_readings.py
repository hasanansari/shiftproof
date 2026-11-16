"""Whether a week holds enough rest, under each way of reading the law and the rota."""

from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from typing import NamedTuple

from shiftproof.config.schema import RestOption
from shiftproof.intervals import Interval, clip, contains, overlap
from shiftproof.weeks import window_of_weeks

DAYS_PER_WEEK = 7


class Week(NamedTuple):
    first_day: date
    timezone: str

    def window(self) -> Interval:
        return window_of_weeks(self.first_day, self.timezone)

    def blocks_of(self, weeks: int) -> list[Interval]:
        # A rota does not say when employment began, which decides how weeks pair up.
        firsts = (self.first_day - timedelta(weeks=back) for back in range(weeks))
        return [window_of_weeks(first, self.timezone, weeks) for first in firsts]

    def longest_rest(self, stretches: Iterable[Interval]) -> timedelta:
        window = self.window()
        rests = (stretch for stretch in stretches if overlap(stretch, window))
        return max((rest.length() for rest in rests), default=timedelta())


class FreeTime(NamedTuple):
    open_ended: Sequence[Interval]
    shown: Sequence[Interval]
    covered: Interval
    declared: Interval | None

    def possible_in(self, blocks: Iterable[Interval]) -> Sequence[Interval]:
        # The dates outside a declared period are unknown, so a week that may be
        # judged with some of them keeps the open ends.
        declared = self.declared
        if declared and all(contains(declared, block) for block in blocks):
            return self.shown
        return self.open_ended


class Reading(NamedTuple):
    free: Sequence[Interval]
    added_hours: int
    in_doubt: bool


def readings_of(
    free: Sequence[Interval], shown: Sequence[Interval], daily_rest_hours: int
) -> tuple[Reading, ...]:
    # The most lenient reading comes first, so a week that fails it fails them all.
    return (
        Reading(free, added_hours=0, in_doubt=False),
        Reading(free, added_hours=daily_rest_hours, in_doubt=True),
        Reading(shown, added_hours=0, in_doubt=True),
    )


def _counts_for(block: Interval, rest: Interval, option: RestOption) -> bool:
    # An option in doubt gets no second benefit of the doubt. If its rests could reach
    # over the edge, one day off a week would count twice, for this week and the next.
    if option.in_doubt:
        return clip(rest, block).length() >= timedelta(hours=option.rest_hours)
    return overlap(rest, block)


def _meets(week: Week, option: RestOption, reading: Reading) -> bool:
    required = timedelta(hours=option.rest_hours + reading.added_hours)
    rests = [stretch for stretch in reading.free if stretch.length() >= required]
    return any(
        sum(_counts_for(block, rest, option) for rest in rests) >= option.rest_periods
        for block in week.blocks_of(option.period_days // DAYS_PER_WEEK)
    )


def first_failed(
    week: Week, options: Sequence[RestOption], readings: Iterable[Reading]
) -> Reading | None:
    sure = [option for option in options if not option.in_doubt]
    for reading in readings:
        usable = sure if reading.in_doubt else options
        if not any(_meets(week, option, reading) for option in usable):
            return reading
    return None

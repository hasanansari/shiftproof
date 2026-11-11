"""Finds what each kind of change can be made to, and works out the changed shifts.

No rule is called here, so the checker stays an outside check of the cases.
"""

from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from itertools import pairwise
from operator import attrgetter
from random import Random
from typing import NamedTuple
from zoneinfo import ZoneInfo

from shiftproof.cases.draws import pick
from shiftproof.cases.limits import (
    YOUNG,
    YOUNG_LONGEST_DAY,
    YOUNG_LONGEST_WEEK,
    Limits,
    limits_for,
)
from shiftproof.cases.patterns import MIDDLE, ShiftPattern
from shiftproof.intervals import (
    Interval,
    clip,
    contains,
    free_stretches,
    overlap,
    unpaid_break,
    working_interval,
    working_time,
)
from shiftproof.model import Employee, Rota, Shift
from shiftproof.selection import shifts_by_start, shifts_by_week
from shiftproof.weeks import window_of_period, window_of_weeks

MINUTE = timedelta(minutes=1)
# By how many minutes a clear case misses the limit. One fixed number would be enough to
# recognise these cases by.
GAP_CLEARLY_SHORT_BY = range(60, 241)
DAY_CLEARLY_OVER_BY = range(15, 91)
LEAST_CLEAR_BREAK_MISS = 5

# Night work by young workers has limits that no rule checks (decision 87).
DAYTIME_STARTS, DAYTIME_ENDS = time(6), time(22)

# Far enough from any generated shift on the day before or after, and close enough to
# both that it leaves no gap of 24 hours.
FILLS_A_DAY_OFF = ShiftPattern(MIDDLE, 360)
DAYS_OFF = 2


class Margin(StrEnum):
    CLEAR = "clear"
    JUST_UNDER = "just_under"
    JUST_ENOUGH = "just_enough"


class Target(NamedTuple):
    replaced: tuple[Shift, ...]
    replacements: tuple[Shift, ...]
    finding_date: date


TargetFinder = Callable[[Rota, Margin, Random], Iterator[Target]]


class _Worker(NamedTuple):
    employee: Employee
    limits: Limits
    shifts: Sequence[Shift]


def _workers_with_limits(rota: Rota) -> Iterator[_Worker]:
    # Nobody has a birthday during a generated rota, so one date settles the limits.
    first_day = min(map(rota.business_date, rota.shifts))
    for employee in rota.employees:
        limits = limits_for(employee, first_day)
        if limits is not None:
            yield _Worker(employee, limits, shifts_by_start(rota, employee))


def _retimed(rota: Rota, shift: Shift, start: datetime, length: timedelta) -> Shift:
    # Each time carries the offset of its own side of a clock change.
    zone = ZoneInfo(rota.timezone)
    return Shift(
        employee_id=shift.employee_id,
        start=start.astimezone(zone),
        end=(start + length).astimezone(zone),
        unpaid_break_minutes=shift.unpaid_break_minutes,
    )


def _in_the_daytime(rota: Rota, day: date, shift: Shift) -> bool:
    zone = ZoneInfo(rota.timezone)
    daytime = Interval(
        start=datetime.combine(day, DAYTIME_STARTS, zone),
        end=datetime.combine(day, DAYTIME_ENDS, zone),
    )
    return contains(daytime, working_interval(shift))


def _minutes_past_the_limit(margin: Margin, clear: range, random: Random) -> int:
    allowed = {
        Margin.CLEAR: clear,
        Margin.JUST_UNDER: range(1, 2),
        Margin.JUST_ENOUGH: range(1),
    }[margin]
    return pick(allowed, random)


def shifts_moved_earlier(
    rota: Rota, margin: Margin, random: Random
) -> Iterator[Target]:
    for worker in _workers_with_limits(rota):
        for previous, shift in pairwise(worker.shifts):
            short_by = _minutes_past_the_limit(margin, GAP_CLEARLY_SHORT_BY, random)
            start = previous.end + worker.limits.daily_rest - short_by * MINUTE
            moved = _retimed(rota, shift, start, shift.end - shift.start)
            in_daytime = _in_the_daytime(rota, rota.business_date(shift), moved)
            if in_daytime and moved.start < shift.start:
                # Daily rest is judged from the start of the shift before the gap.
                yield Target((shift,), (moved,), rota.business_date(previous))


def breaks_made_shorter(rota: Rota, margin: Margin, random: Random) -> Iterator[Target]:
    for worker in _workers_with_limits(rota):
        required = worker.limits.break_minutes
        clear = range(LEAST_CLEAR_BREAK_MISS, required + 1)
        for shift in worker.shifts:
            minutes = required - _minutes_past_the_limit(margin, clear, random)
            changed = shift.model_copy(update={"unpaid_break_minutes": minutes})
            work = working_time(changed)
            still_needed = work > worker.limits.longest_work_without_break
            if still_needed and minutes < shift.unpaid_break_minutes:
                yield Target((shift,), (changed,), rota.business_date(shift))


def _weeks_of_young_workers(rota: Rota) -> Iterator[Sequence[Shift]]:
    for worker in _workers_with_limits(rota):
        if worker.limits is YOUNG:
            yield from shifts_by_week(rota, worker.employee).values()


def _work_on_other_days(shift: Shift, in_week: Sequence[Shift]) -> timedelta:
    others = (other for other in in_week if other != shift)
    return sum(map(working_time, others), timedelta())


def days_made_longer(rota: Rota, margin: Margin, random: Random) -> Iterator[Target]:
    for in_week in _weeks_of_young_workers(rota):
        for shift in in_week:
            over_by = _minutes_past_the_limit(margin, DAY_CLEARLY_OVER_BY, random)
            work = YOUNG_LONGEST_DAY + over_by * MINUTE
            longer = _retimed(rota, shift, shift.start, work + unpaid_break(shift))
            day = rota.business_date(shift)
            # A week over its limit would be a second finding of the same rule.
            week_allows_it = (
                _work_on_other_days(shift, in_week) + work <= YOUNG_LONGEST_WEEK
            )
            is_allowed = week_allows_it and _in_the_daytime(rota, day, longer)
            if is_allowed and longer.end > shift.end:
                yield Target((shift,), (longer,), day)


def _shifts_on_days_off(
    rota: Rota, monday: date, in_week: Sequence[Shift]
) -> tuple[Shift, ...]:
    week = [monday + timedelta(days=n) for n in range(7)]
    days_off = sorted({*week} - {*map(rota.business_date, in_week)})
    zone, employee_id = ZoneInfo(rota.timezone), in_week[0].employee_id
    return tuple(FILLS_A_DAY_OFF.worked_by(employee_id, day, zone) for day in days_off)


def _period_of(rota: Rota) -> Interval:
    if rota.period is None:
        raise ValueError(f"{rota.id} declares no period, so its days off are unknown")
    return window_of_period(rota.period, rota.timezone)


def _longest_rest(rota: Rota, monday: date, shifts: Iterable[Shift]) -> timedelta:
    # A rest counts in full for each week it touches (A17), except outside the period.
    week, period = window_of_weeks(monday, rota.timezone), _period_of(rota)
    free = free_stretches(sorted(shifts, key=attrgetter("start")))
    return max(clip(rest, period).length() for rest in free if overlap(rest, week))


def days_off_filled(rota: Rota, _: Margin, __: Random) -> Iterator[Target]:
    for worker in _workers_with_limits(rota):
        for monday, in_week in shifts_by_week(rota, worker.employee).items():
            added = _shifts_on_days_off(rota, monday, in_week)
            longest = _longest_rest(rota, monday, [*worker.shifts, *added])
            if len(added) == DAYS_OFF and longest < worker.limits.weekly_rest:
                yield Target((), added, monday)

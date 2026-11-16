"""The reading of the law is in ASSUMPTIONS.md, A8 to A10, A16 to A21, A28 to A30."""

from collections.abc import Iterator, Mapping, Sequence
from datetime import date
from itertools import chain
from operator import attrgetter, itemgetter
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import RestOption, WeekStart
from shiftproof.intervals import (
    Interval,
    clip,
    contains,
    free_stretches,
    merge_overlapping,
)
from shiftproof.model import Employee, Finding, Rota, Shift
from shiftproof.rest_readings import (
    DAYS_PER_WEEK,
    FreeTime,
    Reading,
    Week,
    first_failed,
    readings_of,
)
from shiftproof.rules.registry import register_rule
from shiftproof.rules.support import (
    EntryByAge,
    Occurrence,
    Requirement,
    build_finding,
    in_hours_and_minutes,
    requirement_for,
)
from shiftproof.selection import (
    employees_in,
    grouped_by_week,
    shifts_by_business_date,
    shifts_by_start,
)
from shiftproof.weeks import MONDAY, monday_of, window_of_period, window_of_weeks

RULE_ID = "weekly_rest"
NOTHING_ADDED = Requirement(0, ())


class _WeekShape(NamedTuple):
    first_weekdays: Sequence[int]
    called: str


_SHAPES = {
    WeekStart.MONDAY: _WeekShape((MONDAY,), "the week of"),
    WeekStart.ANY_DAY: _WeekShape(range(DAYS_PER_WEEK), "the 7 days from"),
}


class _RestTerms(NamedTuple):
    options: tuple[RestOption, ...]
    daily_rest_hours: Requirement[int]

    def hours_per_week(self) -> int:
        return min(self.options, key=attrgetter("period_days")).rest_hours

    def longest_period_in_weeks(self) -> int:
        return max(option.period_days for option in self.options) // DAYS_PER_WEEK


class _WorkingWeek(NamedTuple):
    week: Week
    requirement: Requirement[_RestTerms]
    free: FreeTime

    def failed_reading(self) -> Reading | None:
        terms = self.requirement.value
        blocks = self.week.blocks_of(terms.longest_period_in_weeks())
        possible = self.free.possible_in(blocks)
        readings = readings_of(possible, self.free.shown, terms.daily_rest_hours.value)
        return first_failed(self.week, terms.options, readings)


class _ShortWeek(NamedTuple):
    working: _WorkingWeek
    reading: Reading
    span: Interval


def _open_to(
    employee: Employee, options: Sequence[RestOption]
) -> tuple[RestOption, ...]:
    return tuple(
        option
        for option in options
        if employee.fortnightly_rest or option.period_days == DAYS_PER_WEEK
    )


def _terms_by_age(employee: Employee, config: ResolvedConfig) -> EntryByAge[_RestTerms]:
    options = config.weekly_rest.parameters
    daily = config.daily_rest
    # Only an adult's weekly rest may have to come on top of daily rest (A19).
    on_top = Requirement(daily.parameters.adult_min_hours, (daily.cited_for_adults(),))
    return EntryByAge(
        config.weekly_rest,
        young=_RestTerms(_open_to(employee, options.young), NOTHING_ADDED),
        adult=_RestTerms(_open_to(employee, options.adult), on_top),
    )


def _shape_of_weeks(config: ResolvedConfig) -> _WeekShape:
    return _SHAPES[config.weekly_rest.parameters.week_start]


def _weeks_with_shifts(rota: Rota) -> Interval:
    dates = [rota.business_date(shift) for shift in rota.shifts]
    first, last = monday_of(min(dates)), monday_of(max(dates))
    weeks = (last - first).days // DAYS_PER_WEEK + 1
    return window_of_weeks(first, rota.timezone, weeks)


def _free_time(rota: Rota, employee: Employee) -> FreeTime:
    declared = window_of_period(rota.period, rota.timezone) if rota.period else None
    covered = declared or _weeks_with_shifts(rota)
    stretches = free_stretches(shifts_by_start(rota, employee))
    shown = [clip(stretch, covered) for stretch in stretches]
    return FreeTime(stretches, shown, covered, declared)


def _weeks_with_work(
    days: Mapping[date, Sequence[Shift]], shape: _WeekShape
) -> list[tuple[date, list[Shift]]]:
    weeks = (grouped_by_week(days, first).items() for first in shape.first_weekdays)
    return sorted(chain.from_iterable(weeks), key=itemgetter(0))


def _is_judged(week: Week, free: FreeTime) -> bool:
    # A Monday week that the rota shows in part is still judged, so that nobody is left
    # out. Doing that for the other days too would flag the edges of every rota.
    starts_on_monday = week.first_day.weekday() == MONDAY
    return starts_on_monday or contains(free.covered, week.window())


def _judged_weeks(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_WorkingWeek]:
    days = shifts_by_business_date(rota, employee)
    if not days:
        return
    free = _free_time(rota, employee)
    terms = _terms_by_age(employee, config)
    shape = _shape_of_weeks(config)
    for first_day, shifts in _weeks_with_work(days, shape):
        week, on_date = Week(first_day, rota.timezone), rota.business_date(shifts[0])
        requirement = requirement_for(employee, on_date, config, terms)
        if requirement is not None and _is_judged(week, free):
            yield _WorkingWeek(week, requirement, free)


def _short_weeks(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_ShortWeek]:
    for working in _judged_weeks(rota, employee, config):
        failed = working.failed_reading()
        if failed is not None:
            yield _ShortWeek(working, failed, working.week.window())


def _describe(short: _ShortWeek, shape: _WeekShape) -> str:
    working, first_day = short.working, short.working.week.first_day
    hours = working.requirement.value.hours_per_week() + short.reading.added_hours
    longest = in_hours_and_minutes(working.week.longest_rest(working.free.shown))
    return f"longest rest in {shape.called} {first_day} is {longest}, {hours}h required"


def _to_finding(
    employee: Employee, run: Sequence[_ShortWeek], shape: _WeekShape
) -> Finding:
    certain = [short for short in run if not short.reading.in_doubt]
    # The law is broken for certain only if no first day of the week avoids it.
    first_weekdays = {short.working.week.first_day.weekday() for short in certain}
    cited = certain or run
    first, requirement = cited[0], cited[0].working.requirement
    on_top = requirement.value.daily_rest_hours
    added = on_top if first.reading.added_hours else NOTHING_ADDED
    span = Interval(start=first.span.start, end=cited[-1].span.end)
    return build_finding(
        RULE_ID,
        Occurrence(employee.id, first.working.week.first_day, span),
        _describe(first, shape),
        *requirement.entries,
        *added.entries,
        in_doubt=len(first_weekdays) < len(shape.first_weekdays),
    )


def _findings_for(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[Finding]:
    shape = _shape_of_weeks(config)
    for run in merge_overlapping(_short_weeks(rota, employee, config)):
        yield _to_finding(employee, run, shape)


@register_rule
class WeeklyRest:
    rule_id = RULE_ID

    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            finding
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for finding in _findings_for(rota, employee, jurisdiction_config)
        ]

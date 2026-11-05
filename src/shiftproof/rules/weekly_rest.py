"""The reading of the law is in ASSUMPTIONS.md, A8 to A10 and A16 to A20."""

from collections.abc import Iterator, Sequence
from datetime import date, timedelta
from operator import attrgetter
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import RestOption
from shiftproof.intervals import Interval, clip, free_stretches, overlap
from shiftproof.model import Employee, Finding, Rota
from shiftproof.rules.registry import register_rule
from shiftproof.rules.support import (
    EntryByAge,
    Occurrence,
    Requirement,
    build_finding,
    in_hours_and_minutes,
    requirement_for,
)
from shiftproof.selection import employees_in, shifts_by_start, shifts_by_week
from shiftproof.weeks import monday_of, window_of_weeks

RULE_ID = "weekly_rest"
DAYS_PER_WEEK = 7
NOTHING_ADDED = Requirement(0, ())


class _RestTerms(NamedTuple):
    options: tuple[RestOption, ...]
    daily_rest_hours: Requirement[int]

    def hours_per_week(self) -> int:
        return min(self.options, key=attrgetter("period_days")).rest_hours


class _Reading(NamedTuple):
    free: Sequence[Interval]
    added_hours: Requirement[int]
    in_doubt: bool


class _WorkingWeek(NamedTuple):
    monday: date
    timezone: str
    requirement: Requirement[_RestTerms]
    free: Sequence[Interval]
    covered: Interval

    def window(self) -> Interval:
        return window_of_weeks(self.monday, self.timezone)

    def blocks_of(self, weeks: int) -> list[Interval]:
        # A rota does not say when employment began, which decides how weeks pair up.
        firsts = (self.monday - timedelta(weeks=back) for back in range(weeks))
        return [window_of_weeks(first, self.timezone, weeks) for first in firsts]

    def free_in_rota(self) -> list[Interval]:
        return [clip(stretch, self.covered) for stretch in self.free]

    def longest_rest(self) -> timedelta:
        window = self.window()
        rests = (rest for rest in self.free_in_rota() if overlap(rest, window))
        return max((rest.length() for rest in rests), default=timedelta())


def _meets(week: _WorkingWeek, option: RestOption, reading: _Reading) -> bool:
    required = timedelta(hours=option.rest_hours + reading.added_hours.value)
    rests = [stretch for stretch in reading.free if stretch.length() >= required]
    return any(
        sum(overlap(rest, block) for rest in rests) >= option.rest_periods
        for block in week.blocks_of(option.period_days // DAYS_PER_WEEK)
    )


def _readings(week: _WorkingWeek) -> tuple[_Reading, ...]:
    # The most lenient reading comes first, so a week that fails it fails them all.
    on_top_of = week.requirement.value.daily_rest_hours
    return (
        _Reading(week.free, NOTHING_ADDED, in_doubt=False),
        _Reading(week.free, on_top_of, in_doubt=True),
        _Reading(week.free_in_rota(), NOTHING_ADDED, in_doubt=True),
    )


def _first_failed(week: _WorkingWeek) -> _Reading | None:
    options = week.requirement.value.options
    for reading in _readings(week):
        if not any(_meets(week, option, reading) for option in options):
            return reading
    return None


def _terms_by_age(config: ResolvedConfig) -> EntryByAge[_RestTerms]:
    options = config.weekly_rest.parameters
    daily = config.daily_rest
    # Only an adult's weekly rest may have to come on top of daily rest (A19).
    adult_daily = Requirement(daily.parameters.adult_min_hours, (daily,))
    return EntryByAge(
        config.weekly_rest,
        young=_RestTerms(options.young, NOTHING_ADDED),
        adult=_RestTerms(options.adult, adult_daily),
    )


def _covered_weeks(rota: Rota) -> Interval:
    dates = [rota.business_date(shift) for shift in rota.shifts]
    first, last = monday_of(min(dates)), monday_of(max(dates))
    weeks = (last - first).days // DAYS_PER_WEEK + 1
    return window_of_weeks(first, rota.timezone, weeks)


def _judged_weeks(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_WorkingWeek]:
    weeks = shifts_by_week(rota, employee)
    if not weeks:
        return
    free = free_stretches(shifts_by_start(rota, employee))
    covered = _covered_weeks(rota)
    terms = _terms_by_age(config)
    for monday, shifts in weeks.items():
        on_date = rota.business_date(shifts[0])
        requirement = requirement_for(employee, on_date, config, terms)
        if requirement is not None:
            yield _WorkingWeek(monday, rota.timezone, requirement, free, covered)


def _describe(week: _WorkingWeek, reading: _Reading) -> str:
    hours = week.requirement.value.hours_per_week() + reading.added_hours.value
    longest = in_hours_and_minutes(week.longest_rest())
    return f"longest rest in the week of {week.monday} is {longest}, {hours}h required"


def _to_finding(employee: Employee, week: _WorkingWeek, reading: _Reading) -> Finding:
    return build_finding(
        RULE_ID,
        Occurrence(employee.id, week.monday, week.window()),
        _describe(week, reading),
        *week.requirement.entries,
        *reading.added_hours.entries,
        in_doubt=reading.in_doubt,
    )


def _findings_for(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[Finding]:
    for week in _judged_weeks(rota, employee, config):
        failed = _first_failed(week)
        if failed is not None:
            yield _to_finding(employee, week, failed)


@register_rule
class WeeklyRest:
    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            finding
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for finding in _findings_for(rota, employee, jurisdiction_config)
        ]

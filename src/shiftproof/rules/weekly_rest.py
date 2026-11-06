"""The reading of the law is in ASSUMPTIONS.md, A8 to A10 and A16 to A20."""

from collections.abc import Iterator, Sequence
from operator import attrgetter
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import RestOption
from shiftproof.intervals import Interval, clip, free_stretches
from shiftproof.model import Employee, Finding, Rota
from shiftproof.rest_readings import (
    DAYS_PER_WEEK,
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
from shiftproof.selection import employees_in, shifts_by_start, shifts_by_week
from shiftproof.weeks import monday_of, window_of_weeks

RULE_ID = "weekly_rest"
NOTHING_ADDED = Requirement(0, ())


class _RestTerms(NamedTuple):
    options: tuple[RestOption, ...]
    daily_rest_hours: Requirement[int]

    def hours_per_week(self) -> int:
        return min(self.options, key=attrgetter("period_days")).rest_hours


class _WorkingWeek(NamedTuple):
    week: Week
    requirement: Requirement[_RestTerms]
    free: Sequence[Interval]
    shown: Sequence[Interval]

    def failed_reading(self) -> Reading | None:
        terms = self.requirement.value
        readings = readings_of(self.free, self.shown, terms.daily_rest_hours.value)
        return first_failed(self.week, terms.options, readings)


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
    adult_daily = Requirement(daily.parameters.adult_min_hours, (daily,))
    return EntryByAge(
        config.weekly_rest,
        young=_RestTerms(_open_to(employee, options.young), NOTHING_ADDED),
        adult=_RestTerms(_open_to(employee, options.adult), adult_daily),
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
    shown = [clip(stretch, covered) for stretch in free]
    terms = _terms_by_age(employee, config)
    for monday, shifts in weeks.items():
        on_date = rota.business_date(shifts[0])
        requirement = requirement_for(employee, on_date, config, terms)
        if requirement is not None:
            week = Week(monday, rota.timezone)
            yield _WorkingWeek(week, requirement, free, shown)


def _describe(working: _WorkingWeek, reading: Reading) -> str:
    hours = working.requirement.value.hours_per_week() + reading.added_hours
    longest = in_hours_and_minutes(working.week.longest_rest(working.shown))
    monday = working.week.monday
    return f"longest rest in the week of {monday} is {longest}, {hours}h required"


def _to_finding(employee: Employee, working: _WorkingWeek, reading: Reading) -> Finding:
    week, requirement = working.week, working.requirement
    added = requirement.value.daily_rest_hours if reading.added_hours else NOTHING_ADDED
    return build_finding(
        RULE_ID,
        Occurrence(employee.id, week.monday, week.window()),
        _describe(working, reading),
        *requirement.entries,
        *added.entries,
        in_doubt=reading.in_doubt,
    )


def _findings_for(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[Finding]:
    for working in _judged_weeks(rota, employee, config):
        failed = working.failed_reading()
        if failed is not None:
            yield _to_finding(employee, working, failed)


@register_rule
class WeeklyRest:
    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            finding
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for finding in _findings_for(rota, employee, jurisdiction_config)
        ]

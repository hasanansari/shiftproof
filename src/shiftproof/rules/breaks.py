"""The reading of the law is in ASSUMPTIONS.md, A9 to A14, A26 and A27."""

from collections.abc import Iterator, Sequence
from datetime import date, timedelta
from itertools import pairwise
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import BreakTier
from shiftproof.intervals import Interval, unpaid_break, working_time
from shiftproof.model import Employee, Finding, Rota, Shift
from shiftproof.rules.registry import register_rule
from shiftproof.rules.support import (
    EntryByAge,
    Occurrence,
    Requirement,
    build_finding,
    in_hours_and_minutes,
    requirement_for,
)
from shiftproof.selection import employees_in, shifts_by_business_date

RULE_ID = "breaks"


class _BreakTerms(NamedTuple):
    tiers: tuple[BreakTier, ...]
    parts_may_count: bool
    each_stretch_may_count: bool

    def required_after(self, working_time: timedelta) -> timedelta:
        exceeded = (
            tier.break_minutes
            for tier in self.tiers
            if working_time > timedelta(minutes=tier.working_time_over_minutes)
        )
        return timedelta(minutes=max(exceeded, default=0))


def _split_at_gaps(
    shifts: Sequence[Shift], long_enough: timedelta
) -> list[list[Shift]]:
    stretches = [[shifts[0]]]
    for earlier, later in pairwise(shifts):
        if later.start - earlier.end >= long_enough:
            stretches.append([])
        stretches[-1].append(later)
    return stretches


class _WorkingDay(NamedTuple):
    business_date: date
    shifts: Sequence[Shift]
    requirement: Requirement[_BreakTerms]

    def working_time(self) -> timedelta:
        return sum(map(working_time, self.shifts), timedelta())

    def breaks(self) -> list[timedelta]:
        # Time off between two shifts counts, or a split shift with an hour off in the
        # middle would be reported as having no break.
        gaps = [later.start - earlier.end for earlier, later in pairwise(self.shifts)]
        return [*map(unpaid_break, self.shifts), *gaps]

    def required_break(self) -> timedelta:
        return self.requirement.value.required_after(self.working_time())

    def falls_short(self) -> bool:
        return max(self.breaks()) < self.required_break()

    def parts_may_be_enough(self) -> bool:
        total = sum(self.breaks(), timedelta())
        return self.requirement.value.parts_may_count and total >= self.required_break()

    def stretches(self) -> Iterator["_WorkingDay"]:
        for tier in self.requirement.value.tiers:
            long_enough = timedelta(minutes=tier.break_minutes)
            for shifts in _split_at_gaps(self.shifts, long_enough):
                yield self._replace(shifts=shifts)


class _Shortfall(NamedTuple):
    work: _WorkingDay
    counted_over: str
    in_doubt: bool


def _shortfall_of(day: _WorkingDay) -> _Shortfall | None:
    if day.falls_short():
        return _Shortfall(day, "", day.parts_may_be_enough())
    stretches = day.stretches() if day.requirement.value.each_stretch_may_count else ()
    for stretch in stretches:
        if stretch.falls_short():
            return _Shortfall(stretch, " in one stretch", in_doubt=True)
    return None


def _terms_by_age(config: ResolvedConfig) -> EntryByAge[_BreakTerms]:
    breaks = config.breaks.parameters
    return EntryByAge(
        config.breaks,
        young=_BreakTerms(
            breaks.young, breaks.young_parts_may_count, breaks.each_stretch_may_count
        ),
        adult=_BreakTerms(
            breaks.adult, breaks.adult_parts_may_count, breaks.each_stretch_may_count
        ),
    )


def _judged_days(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_WorkingDay]:
    terms = _terms_by_age(config)
    for on_date, shifts in shifts_by_business_date(rota, employee).items():
        requirement = requirement_for(employee, on_date, config, terms)
        if requirement is not None:
            yield _WorkingDay(on_date, shifts, requirement)


def _describe(short: _Shortfall) -> str:
    minute, work = timedelta(minutes=1), short.work
    worked = in_hours_and_minutes(work.working_time())
    return (
        f"{worked} of working time{short.counted_over}, "
        f"longest break {max(work.breaks()) // minute}m, "
        f"{work.required_break() // minute}m required"
    )


def _to_finding(employee: Employee, short: _Shortfall) -> Finding:
    work = short.work
    span = Interval(start=work.shifts[0].start, end=work.shifts[-1].end)
    return build_finding(
        RULE_ID,
        Occurrence(employee.id, work.business_date, span),
        _describe(short),
        *work.requirement.entries,
        in_doubt=short.in_doubt,
    )


def _findings_for(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[Finding]:
    for day in _judged_days(rota, employee, config):
        short = _shortfall_of(day)
        if short is not None:
            yield _to_finding(employee, short)


@register_rule
class Breaks:
    rule_id = RULE_ID

    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            finding
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for finding in _findings_for(rota, employee, jurisdiction_config)
        ]

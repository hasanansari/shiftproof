"""The reading of the law behind this rule is in ASSUMPTIONS.md, A9 to A14."""

from collections.abc import Iterator, Sequence
from datetime import date, timedelta
from itertools import pairwise
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import BreakTier
from shiftproof.intervals import Interval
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
    may_be_split: bool

    def required_after(self, working_time: timedelta) -> timedelta:
        exceeded = (
            tier.break_minutes
            for tier in self.tiers
            if working_time > timedelta(minutes=tier.working_time_over_minutes)
        )
        return timedelta(minutes=max(exceeded, default=0))


def _unpaid_break(shift: Shift) -> timedelta:
    return timedelta(minutes=shift.unpaid_break_minutes)


def _working_time(shift: Shift) -> timedelta:
    return shift.end - shift.start - _unpaid_break(shift)


class _WorkingDay(NamedTuple):
    business_date: date
    shifts: Sequence[Shift]
    requirement: Requirement[_BreakTerms]

    def working_time(self) -> timedelta:
        return sum(map(_working_time, self.shifts), timedelta())

    def breaks(self) -> list[timedelta]:
        # Time off between two shifts counts, or a split shift with an hour off in the
        # middle would be reported as having no break.
        gaps = [later.start - earlier.end for earlier, later in pairwise(self.shifts)]
        return [*map(_unpaid_break, self.shifts), *gaps]

    def required_break(self) -> timedelta:
        return self.requirement.value.required_after(self.working_time())

    def falls_short(self) -> bool:
        return max(self.breaks()) < self.required_break()

    def may_be_lawfully_split(self) -> bool:
        total = sum(self.breaks(), timedelta())
        return self.requirement.value.may_be_split and total >= self.required_break()


def _terms_by_age(config: ResolvedConfig) -> EntryByAge[_BreakTerms]:
    breaks = config.breaks
    # A young worker's break has to be consecutive only if that is possible, and a rota
    # does not show whether it was.
    return EntryByAge(
        breaks,
        young=_BreakTerms(breaks.parameters.young, may_be_split=True),
        adult=_BreakTerms(breaks.parameters.adult, may_be_split=False),
    )


def _judged_days(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_WorkingDay]:
    terms = _terms_by_age(config)
    for on_date, shifts in shifts_by_business_date(rota, employee).items():
        requirement = requirement_for(employee, on_date, config, terms)
        if requirement is not None:
            yield _WorkingDay(on_date, shifts, requirement)


def _describe(day: _WorkingDay) -> str:
    minute = timedelta(minutes=1)
    return (
        f"{in_hours_and_minutes(day.working_time())} of working time, "
        f"longest break {max(day.breaks()) // minute}m, "
        f"{day.required_break() // minute}m required"
    )


def _to_finding(employee: Employee, day: _WorkingDay) -> Finding:
    span = Interval(start=day.shifts[0].start, end=day.shifts[-1].end)
    return build_finding(
        RULE_ID,
        Occurrence(employee.id, day.business_date, span),
        _describe(day),
        *day.requirement.entries,
        in_doubt=day.may_be_lawfully_split(),
    )


@register_rule
class Breaks:
    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            _to_finding(employee, day)
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for day in _judged_days(rota, employee, jurisdiction_config)
            if day.falls_short()
        ]

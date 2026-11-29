"""Ways to change a clean rota, each with the finding it should cause.

No rule is called here. build.py compares every answer with the checker.
"""

from datetime import date
from enum import StrEnum
from operator import attrgetter
from random import Random
from typing import NamedTuple

from shiftproof.cases.targets import (
    Margin,
    Target,
    TargetFinder,
    breaks_traded,
    days_made_longer,
    days_off_filled,
    shifts_moved_earlier,
)
from shiftproof.model import FrozenModel, Rota, Severity


class Family(StrEnum):
    """Each value is the id of the rule that the change is aimed at."""

    DAILY_REST = "daily_rest"
    BREAKS = "breaks"
    YOUNG_HOURS = "young_hours"
    WEEKLY_REST = "weekly_rest"


class Expectation(FrozenModel):
    rule_id: str
    severity: Severity
    employee_id: str
    business_date: date


LAWFUL_MARGINS = (Margin.JUST_ENOUGH, Margin.PLENTY)


class Mutated(NamedTuple):
    rota: Rota
    answer: tuple[Expectation, ...]


class Mutation(NamedTuple):
    family: Family
    margin: Margin
    find_targets: TargetFinder
    needs: str

    def targets(self, rota: Rota, random: Random) -> list[Target]:
        return list(self.find_targets(rota, self.margin, random))

    def apply(self, rota: Rota, target: Target) -> Mutated:
        return Mutated(_with_replacements(rota, target), self._answer(target))

    def _answer(self, target: Target) -> tuple[Expectation, ...]:
        if self.margin in LAWFUL_MARGINS:
            return ()
        expected = Expectation(
            rule_id=self.family.value,
            severity=Severity.VIOLATION,
            employee_id=target.replacements[0].employee_id,
            business_date=target.finding_date,
        )
        return (expected,)


def _with_replacements(rota: Rota, target: Target) -> Rota:
    kept = [shift for shift in rota.shifts if shift not in target.replaced]
    # The order of a generated rota, or an added shift would stand out at the end.
    shifts = sorted(
        [*kept, *target.replacements], key=attrgetter("employee_id", "start")
    )
    return Rota(
        id=rota.id,
        timezone=rota.timezone,
        period=rota.period,
        employees=rota.employees,
        shifts=tuple(shifts),
    )


_CHANGES_AT_A_LIMIT: tuple[tuple[Family, TargetFinder, str], ...] = (
    (
        Family.DAILY_REST,
        shifts_moved_earlier,
        "a shift of an adult or a 17-year-old that stays between 06:00 and 22:00 "
        "when it moves closer to the one before",
    ),
    (
        Family.BREAKS,
        breaks_traded,
        "a shift of an adult or a 17-year-old with a longer break than that, "
        "and another shift that has that break and can take the longer one",
    ),
    (
        Family.YOUNG_HOURS,
        days_made_longer,
        "a shift of a 17-year-old that still ends by 22:00 when it gets longer, "
        "in a week that stays within 40 hours",
    ),
)


def _with_margin(margin: Margin) -> tuple[Mutation, ...]:
    return tuple(
        Mutation(family, margin, find_targets, needs)
        for family, find_targets, needs in _CHANGES_AT_A_LIMIT
    )


VIOLATIONS_PAST_A_LIMIT = (
    *_with_margin(Margin.CLEAR),
    *_with_margin(Margin.JUST_UNDER),
)
VIOLATIONS = (
    *VIOLATIONS_PAST_A_LIMIT,
    Mutation(
        Family.WEEKLY_REST,
        Margin.CLEAR,
        days_off_filled,
        "a week of an adult or a 17-year-old with two days off and no other long rest",
    ),
)
AT_A_LIMIT = _with_margin(Margin.JUST_ENOUGH)
LAWFUL_SEVEN_DAYS = Mutation(
    Family.WEEKLY_REST,
    Margin.PLENTY,
    days_off_filled,
    "a week of an adult or a 17-year-old with two days off, "
    "and two more right before or after it",
)

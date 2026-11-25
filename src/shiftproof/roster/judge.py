"""Finds everything that is wrong with a roster. It has the brief and never the key."""

from collections.abc import Collection, Sequence
from enum import StrEnum
from itertools import chain, combinations
from operator import attrgetter
from typing import NamedTuple

from shiftproof.checker import check_rota
from shiftproof.intervals import overlap
from shiftproof.model import Finding, repeated
from shiftproof.roster.answers import Roster
from shiftproof.roster.brief import Assignment, Brief


class RosterFailure(StrEnum):
    """In this order, so every failed case has the first kind that applies."""

    NO_ANSWER = "no answer"
    UNKNOWN_SLOT = "unknown slot"
    REPEATED_SLOT = "slot assigned twice"
    UNKNOWN_EMPLOYEE = "unknown employee"
    OVERLAP = "overlap"
    INCOMPLETE = "incomplete"
    UNLAWFUL = "unlawful"


Problems = dict[RosterFailure, tuple[str, ...]]


class Clash(NamedTuple):
    """Two slots that one employee cannot both work."""

    employee_id: str
    slots: tuple[str, str]


class Judgement(NamedTuple):
    # The ids that each kind of failure in the answer is about.
    problems: Problems
    clashes: tuple[Clash, ...]
    # Slots with an assignment that can be put into a rota.
    filled: int
    # What the checker finds in the rota that these assignments make.
    findings: tuple[Finding, ...]


def _placeable(brief: Brief, roster: Roster) -> list[Assignment]:
    """The assignments that are right when each is looked at by itself."""
    twice = repeated(each.slot for each in roster.assignments)
    slots = {slot.id for slot in brief.slots}.difference(twice)
    employees = {employee.id for employee in brief.employees}
    return [
        each
        for each in roster.assignments
        if each.slot in slots and each.employee_id in employees
    ]


def _clashes(brief: Brief, assignments: Sequence[Assignment]) -> tuple[Clash, ...]:
    spans = {slot.id: slot.interval() for slot in brief.slots}
    in_order = sorted(assignments, key=attrgetter("slot"))
    return tuple(
        Clash(one.employee_id, (one.slot, other.slot))
        for one, other in combinations(in_order, 2)
        if one.employee_id == other.employee_id
        and overlap(spans[one.slot], spans[other.slot])
    )


def _problems_in(brief: Brief, roster: Roster, clashing: Collection[str]) -> Problems:
    given = [each.slot for each in roster.assignments]
    slots = {slot.id for slot in brief.slots}
    employees = {employee.id for employee in brief.employees}
    ids: dict[RosterFailure, Collection[str]] = {
        RosterFailure.UNKNOWN_SLOT: set(given) - slots,
        RosterFailure.REPEATED_SLOT: repeated(given),
        RosterFailure.UNKNOWN_EMPLOYEE: (
            {each.employee_id for each in roster.assignments} - employees
        ),
        RosterFailure.OVERLAP: clashing,
        RosterFailure.INCOMPLETE: slots.difference(given),
    }
    return {kind: tuple(sorted(about)) for kind, about in ids.items() if about}


def judge(brief: Brief, roster: Roster) -> Judgement:
    placeable = _placeable(brief, roster)
    clashes = _clashes(brief, placeable)
    clashing = {*chain.from_iterable(clash.slots for clash in clashes)}
    valid = [each for each in placeable if each.slot not in clashing]
    return Judgement(
        problems=_problems_in(brief, roster, clashing),
        clashes=clashes,
        filled=len(valid),
        findings=check_rota(brief.filled_by(valid)).findings,
    )

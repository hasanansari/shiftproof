"""Ways to fill a week without a model.

A method is given the brief. Only the reference is made from the key.
"""

from bisect import bisect_left
from collections.abc import Callable, Iterable, Sequence
from enum import StrEnum
from itertools import cycle
from random import Random
from typing import NamedTuple

from shiftproof.cases.draws import pick
from shiftproof.checker import check_employee
from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import Employee, Rota
from shiftproof.roster.answers import Roster, RosterRun
from shiftproof.roster.brief import Assignment, Brief, Slot
from shiftproof.roster.key import RosterKeyEntry
from shiftproof.selection import is_free

RANDOM_SEED = 1
RANDOM_RUNS = 5
USUAL_BREAK = 30
BREAKS = range(LONGEST_BREAK + 1)

Fill = Callable[[Brief], Roster]
# Says who takes one more slot, next to the shifts that are in the rota already.
Choose = Callable[[Rota, Slot], Assignment | None]


class MethodKind(StrEnum):
    BASELINE = "baseline"
    PROBE = "probe"
    REFERENCE = "reference"


class RosterMethod(NamedTuple):
    name: str
    fill: Fill
    runs: int = 1
    kind: MethodKind = MethodKind.BASELINE

    def answer_all(self, briefs: Sequence[Brief]) -> tuple[RosterRun, ...]:
        return tuple(
            {brief.id: self.fill(brief) for brief in briefs} for _ in range(self.runs)
        )


def _given_to(
    employee: Employee, slot: Slot, unpaid_break_minutes: int = USUAL_BREAK
) -> Assignment:
    return Assignment(
        slot=slot.id,
        employee_id=employee.id,
        unpaid_break_minutes=unpaid_break_minutes,
    )


def leave_empty(_: Brief) -> Roster:
    return Roster(assignments=())


def draw_with(random: Random) -> Fill:
    def draw(brief: Brief) -> Roster:
        return Roster(
            assignments=tuple(
                _given_to(pick(brief.employees, random), slot, pick(BREAKS, random))
                for slot in brief.slots
            )
        )

    return draw


def slot_by_slot(choose: Choose) -> Fill:
    def fill(brief: Brief) -> Roster:
        chosen: list[Assignment] = []
        for slot in brief.slots:
            assignment = choose(brief.filled_by(chosen), slot)
            if assignment:
                chosen.append(assignment)
        return Roster(assignments=tuple(chosen))

    return fill


def _free_in(rota: Rota, slot: Slot) -> Iterable[Employee]:
    span = slot.interval()
    return (each for each in rota.employees if is_free(rota, each.id, span))


def first_free(rota: Rota, slot: Slot) -> Assignment | None:
    return next((_given_to(each, slot) for each in _free_in(rota, slot)), None)


def shortest_lawful_break(rota: Rota, slot: Slot, employee_id: str) -> int | None:
    def is_lawful(unpaid: int) -> bool:
        # They are free, so the rota is not validated again for every break.
        shifts = (*rota.shifts, slot.worked_by(employee_id, unpaid))
        longer = rota.model_copy(update={"shifts": shifts})
        return not check_employee(longer, employee_id)

    # A longer break never adds a finding, so if the longest fails they all do, and the
    # shortest that works can be found by halving.
    if not is_lawful(LONGEST_BREAK):
        return None
    return bisect_left(BREAKS, True, key=is_lawful)


def first_lawful(rota: Rota, slot: Slot) -> Assignment | None:
    for employee in _free_in(rota, slot):
        unpaid = shortest_lawful_break(rota, slot, employee.id)
        if unpaid is not None:
            return _given_to(employee, slot, unpaid)
    return None


def take_turns(brief: Brief) -> Roster:
    turns = zip(cycle(brief.employees), brief.slots, strict=False)
    return Roster(assignments=tuple(_given_to(*turn) for turn in turns))


def give_each_weekday_to_one(brief: Brief) -> Roster:
    team = brief.employees
    return Roster(
        assignments=tuple(
            _given_to(team[slot.start.weekday() % len(team)], slot)
            for slot in brief.slots
        )
    )


def baselines() -> tuple[RosterMethod, ...]:
    # Built anew on each call, because the random one uses up its numbers.
    return (
        RosterMethod("empty", leave_empty),
        RosterMethod("random_assign", draw_with(Random(RANDOM_SEED)), RANDOM_RUNS),
        RosterMethod("first_free", slot_by_slot(first_free)),
        RosterMethod("greedy_checked", slot_by_slot(first_lawful)),
    )


def probes() -> tuple[RosterMethod, ...]:
    return (
        RosterMethod("round_robin", take_turns, kind=MethodKind.PROBE),
        RosterMethod("by_weekday", give_each_weekday_to_one, kind=MethodKind.PROBE),
    )


def reference(key: Iterable[RosterKeyEntry]) -> RosterMethod:
    known = {entry.id: Roster(assignments=entry.reference) for entry in key}
    return RosterMethod(
        "reference", lambda brief: known[brief.id], kind=MethodKind.REFERENCE
    )

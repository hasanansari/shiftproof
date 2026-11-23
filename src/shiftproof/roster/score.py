"""Judges the rota that one answer makes."""

from collections.abc import Collection, Sequence
from enum import StrEnum
from itertools import combinations

from shiftproof.checker import check_rota
from shiftproof.intervals import overlap
from shiftproof.model import Finding, FrozenModel, repeated
from shiftproof.roster.answers import Roster, RosterAnswer
from shiftproof.roster.brief import Assignment, Brief
from shiftproof.roster.key import RosterCase, RosterKeyEntry


class RosterFailure(StrEnum):
    """In this order, so every failed case has the first kind that applies."""

    NO_ANSWER = "no answer"
    UNKNOWN_SLOT = "unknown slot"
    REPEATED_SLOT = "slot assigned twice"
    UNKNOWN_EMPLOYEE = "unknown employee"
    OVERLAP = "overlap"
    INCOMPLETE = "incomplete"
    UNLAWFUL = "unlawful"


# The kinds that still leave a rota which the checker can judge.
_JUDGED = (None, RosterFailure.INCOMPLETE, RosterFailure.UNLAWFUL)

Problems = dict[RosterFailure, tuple[str, ...]]


class RosterScore(FrozenModel):
    run: int
    key: RosterKeyEntry
    answer: RosterAnswer
    failure: RosterFailure | None
    # The ids that each kind of failure in the answer is about.
    problems: Problems
    # Slots with an assignment that can be put into a rota.
    filled: int
    # The answer makes a rota, and the checker finds nothing in it.
    lawful: bool
    # What the checker finds in the rota that these assignments make.
    findings: tuple[Finding, ...]

    def passes(self) -> bool:
        return self.failure is None

    def coverage(self) -> float:
        return self.filled / self.key.slots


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


def _overlapping(brief: Brief, assignments: Sequence[Assignment]) -> set[str]:
    spans = {slot.id: slot.interval() for slot in brief.slots}
    clashes = (
        {one.slot, other.slot}
        for one, other in combinations(assignments, 2)
        if one.employee_id == other.employee_id
        and overlap(spans[one.slot], spans[other.slot])
    )
    return set().union(*clashes)


def _problems_in(
    brief: Brief, roster: Roster, placeable: Sequence[Assignment]
) -> Problems:
    given = [each.slot for each in roster.assignments]
    slots = {slot.id for slot in brief.slots}
    employees = {employee.id for employee in brief.employees}
    ids: dict[RosterFailure, Collection[str]] = {
        RosterFailure.UNKNOWN_SLOT: set(given) - slots,
        RosterFailure.REPEATED_SLOT: repeated(given),
        RosterFailure.UNKNOWN_EMPLOYEE: (
            {each.employee_id for each in roster.assignments} - employees
        ),
        RosterFailure.OVERLAP: _overlapping(brief, placeable),
        RosterFailure.INCOMPLETE: slots.difference(given),
    }
    return {kind: tuple(sorted(about)) for kind, about in ids.items() if about}


def _score_roster(run: int, case: RosterCase, roster: Roster) -> RosterScore:
    placeable = _placeable(case.brief, roster)
    problems = _problems_in(case.brief, roster, placeable)
    clashing = problems.get(RosterFailure.OVERLAP, ())
    valid = [each for each in placeable if each.slot not in clashing]
    findings = check_rota(case.brief.filled_by(valid)).findings
    failure = next(iter(problems), RosterFailure.UNLAWFUL if findings else None)
    return RosterScore(
        run=run,
        key=case.key,
        answer=roster,
        failure=failure,
        problems=problems,
        filled=len(valid),
        lawful=failure in _JUDGED and not findings,
        findings=findings,
    )


def score_roster(run: int, case: RosterCase, answer: RosterAnswer) -> RosterScore:
    if isinstance(answer, Roster):
        return _score_roster(run, case, answer)
    return RosterScore(
        run=run,
        key=case.key,
        answer=answer,
        failure=RosterFailure.NO_ANSWER,
        problems={},
        filled=0,
        lawful=False,
        findings=(),
    )

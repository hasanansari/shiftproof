"""Finds every lawful cover by trying them all.

Only the checker says what is lawful. That makes the solver part of the key and never a
competitor of an agent (decision 135).
"""

from collections.abc import Sequence
from itertools import groupby

from shiftproof.checker import check_rota, first_business_date
from shiftproof.cover.key import (
    Candidate,
    Consequence,
    CoverKeyEntry,
    Outcome,
    bucket_of,
)
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.model import Rota

BREAKS = range(LONGEST_BREAK + 1)


def _part_of(rota: Rota, employee_id: str) -> Rota:
    own = tuple(shift for shift in rota.shifts if shift.employee_id == employee_id)
    themselves = tuple(each for each in rota.employees if each.id == employee_id)
    return rota.model_copy(update={"employees": themselves, "shifts": own})


def what_is_found(
    situation: Situation, employee_id: str, unpaid: int
) -> tuple[Consequence, ...]:
    covered = situation.covered_by(employee_id, unpaid)
    # Every rule judges one employee at a time, so the others are left out to save time.
    # The date of the parameters still comes from the whole rota.
    own, as_of = _part_of(covered, employee_id), first_business_date(covered)
    return tuple(
        Consequence(
            rule_id=finding.rule_id,
            severity=finding.severity,
            business_date=finding.business_date,
        )
        for finding in check_rota(own, as_of).findings
    )


def who_can_cover(situation: Situation, breaks: Sequence[int]) -> list[str]:
    return [
        employee_id
        for employee_id in situation.free_colleagues()
        if any(not what_is_found(situation, employee_id, unpaid) for unpaid in breaks)
    ]


def _outcomes(situation: Situation, employee_id: str) -> Sequence[Outcome]:
    found = {each: what_is_found(situation, employee_id, each) for each in BREAKS}
    alike = (list(breaks) for _, breaks in groupby(found, key=found.__getitem__))
    outcomes = [
        Outcome(
            shortest_break=breaks[0],
            longest_break=breaks[-1],
            findings=found[breaks[0]],
        )
        for breaks in alike
    ]
    return sorted(outcomes, key=lambda outcome: len(outcome.findings))


def solve(situation: Situation) -> CoverKeyEntry:
    free = situation.free_colleagues()
    candidates = [
        Candidate(employee_id=each, outcomes=tuple(_outcomes(situation, each)))
        for each in free
    ]
    feasible = [each for each in candidates if not each.outcomes[0].findings]
    return CoverKeyEntry(
        id=situation.rota.id,
        bucket=bucket_of(len(feasible)),
        sick_employee_id=situation.sick_employee_id,
        feasible=tuple(feasible),
        blocked=tuple(each for each in candidates if each.outcomes[0].findings),
        overlap=tuple(each for each in situation.colleagues() if each not in free),
    )

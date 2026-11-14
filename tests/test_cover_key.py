"""Compares the key of many cases with what the checker finds."""

from collections.abc import Sequence
from datetime import date

import pytest

from shiftproof.checker import check_rota
from shiftproof.cover.build import CoverCase
from shiftproof.cover.key import Outcome, bucket_of
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.cover.solver import who_can_cover
from tests.builders import covers

# Ten seeds with one copy make 40 cases, ten in each bucket.
SEEDS = range(10)
Found = list[tuple[str, str, str, date]]


@pytest.fixture(scope="module")
def cases() -> list[CoverCase]:
    return [case for seed in SEEDS for case in covers(seed, 1)]


def outcomes_of(cases: Sequence[CoverCase]) -> list[tuple[Situation, str, Outcome]]:
    return [
        (case.situation, candidate.employee_id, outcome)
        for case in cases
        for candidate in case.key.candidates()
        for outcome in candidate.outcomes
    ]


def found_in_the_whole_rota(
    situation: Situation, employee_id: str, unpaid: int
) -> Found:
    findings = check_rota(situation.covered_by(employee_id, unpaid)).findings
    return [
        (each.employee_id, each.rule_id, each.severity, each.business_date)
        for each in findings
    ]


def said_in_the_key(employee_id: str, outcome: Outcome) -> Found:
    return [
        (employee_id, each.rule_id, each.severity, each.business_date)
        for each in outcome.findings
    ]


# The solver checks one employee. The whole rota takes eight times as long, so most
# cases are checked at both ends of each outcome, and those of one seed at every break.
def test_key_is_what_the_checker_finds_in_the_whole_rota(
    cases: list[CoverCase],
) -> None:
    for situation, employee_id, outcome in outcomes_of(cases):
        for unpaid in {outcome.shortest_break, outcome.longest_break}:
            assert found_in_the_whole_rota(
                situation, employee_id, unpaid
            ) == said_in_the_key(employee_id, outcome)


def test_key_is_what_the_checker_finds_at_every_break(cases: list[CoverCase]) -> None:
    for situation, employee_id, outcome in outcomes_of(cases[:4]):
        said = said_in_the_key(employee_id, outcome)
        for unpaid in outcome.breaks():
            assert found_in_the_whole_rota(situation, employee_id, unpaid) == said


def test_feasible_means_that_some_break_leaves_nothing(cases: list[CoverCase]) -> None:
    for case in cases:
        assert case.key.bucket is bucket_of(len(case.key.feasible))
        for candidate in case.key.candidates():
            breaks = [each for part in candidate.outcomes for each in part.breaks()]
            assert sorted(breaks) == list(range(LONGEST_BREAK + 1))
            works = any(not outcome.findings for outcome in candidate.outcomes)
            assert (candidate in case.key.feasible) == works


def test_everyone_but_the_sick_employee_is_in_the_key_once(
    cases: list[CoverCase],
) -> None:
    for case in cases:
        listed = [each.employee_id for each in case.key.candidates()]
        assert sorted([*listed, *case.key.overlap]) == case.situation.colleagues()
        assert case.situation.sick_employee_id not in case.situation.colleagues()


def able_in_the_key(case: CoverCase) -> list[str]:
    return [each.employee_id for each in case.key.feasible]


def test_no_break_over_an_hour_lets_anyone_else_cover(cases: list[CoverCase]) -> None:
    # A long vacancy has over 500 breaks, so four seeds try them all. For the others
    # the longest one is enough, because a longer break never adds a finding.
    for case in cases[:16]:
        every_break = range(case.situation.minutes())
        assert who_can_cover(case.situation, every_break) == able_in_the_key(case)
    for case in cases:
        longest = case.situation.minutes() - 1
        assert who_can_cover(case.situation, [longest]) == able_in_the_key(case)


def test_rota_of_a_case_has_no_finding_by_itself(cases: list[CoverCase]) -> None:
    for case in cases:
        assert check_rota(case.situation.rota).findings == ()

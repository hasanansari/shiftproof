from collections.abc import Sequence
from datetime import date

import pytest
from pydantic import ValidationError

from shiftproof.config.resolve import NotConfiguredError
from shiftproof.cover.key import Bucket, Outcome
from shiftproof.cover.situation import Situation
from shiftproof.cover.solver import BREAKS, solve, what_is_found, who_can_cover
from shiftproof.intervals import working_interval
from shiftproof.model import Rota
from tests.builders import (
    ADULT,
    AGED_16,
    AGED_17,
    SICK,
    WEDNESDAY_NOON,
    Span,
    sick_call,
    worked,
    worker,
)


def daily(hours: Span, *days: int) -> tuple[Span, ...]:
    start, end = hours
    return tuple(
        (f"2026-11-{day:02}T{start}", f"2026-11-{day:02}T{end}") for day in days
    )


def in_words(outcome: Outcome) -> tuple[int, int, list[str]]:
    findings = [
        f"{each.severity} {each.rule_id} {each.business_date.day}"
        for each in outcome.findings
    ]
    return outcome.shortest_break, outcome.longest_break, findings


@pytest.mark.parametrize(
    ("born", "own", "vacancy", "outcomes"),
    [
        pytest.param(
            ADULT,
            [("2026-11-03T16:00", "2026-11-03T22:00")],
            ("2026-11-04T07:00", "2026-11-04T13:00"),
            [(0, 60, ["VIOLATION daily_rest 3"])],
            id="rest too short before",
        ),
        pytest.param(
            ADULT,
            [("2026-11-05T06:00", "2026-11-05T12:00")],
            ("2026-11-04T15:00", "2026-11-04T21:00"),
            [(0, 60, ["VIOLATION daily_rest 4"])],
            id="rest too short after",
        ),
        pytest.param(
            ADULT,
            daily(("08:00", "14:00"), 2, 3, 5, 6, 7, 8, 9),
            ("2026-11-04T08:00", "2026-11-04T14:00"),
            [(0, 60, ["VIOLATION weekly_rest 2"])],
            id="no weekly rest left",
        ),
        pytest.param(
            ADULT,
            daily(("08:00", "14:00"), 2, 3, 6, 7, 8, 9),
            ("2026-11-04T16:00", "2026-11-04T22:00"),
            [(0, 60, ["NEEDS_REVIEW weekly_rest 2"])],
            id="34 hours of weekly rest left",
        ),
        pytest.param(
            ADULT,
            [],
            ("2026-11-04T08:00", "2026-11-04T16:00"),
            [(20, 60, []), (0, 19, ["VIOLATION breaks 4"])],
            id="adult who needs a break",
        ),
        pytest.param(
            AGED_17,
            [],
            ("2026-11-04T09:00", "2026-11-04T17:45"),
            [
                (45, 60, []),
                (30, 44, ["VIOLATION young_hours 4"]),
                (0, 29, ["VIOLATION breaks 4", "VIOLATION young_hours 4"]),
            ],
            id="young day over 8 hours that a longer break rescues",
        ),
        pytest.param(
            AGED_17,
            [],
            ("2026-11-04T08:00", "2026-11-04T18:00"),
            [
                (30, 60, ["VIOLATION young_hours 4"]),
                (0, 29, ["VIOLATION breaks 4", "VIOLATION young_hours 4"]),
            ],
            id="young day over 8 hours that no break rescues",
        ),
        pytest.param(
            AGED_17,
            [
                ("2026-11-03T17:30", "2026-11-03T22:00"),
                ("2026-11-04T11:15", "2026-11-04T15:00"),
            ],
            ("2026-11-04T08:00", "2026-11-04T11:00"),
            [
                (30, 60, ["VIOLATION daily_rest 3"]),
                (0, 14, ["VIOLATION daily_rest 3", "VIOLATION breaks 4"]),
                (15, 29, ["VIOLATION daily_rest 3", "NEEDS_REVIEW breaks 4"]),
            ],
            id="shorter break first among outcomes that are as bad",
        ),
        pytest.param(
            AGED_16,
            [],
            ("2026-11-04T08:00", "2026-11-04T18:00"),
            [
                (30, 60, ["NEEDS_REVIEW young_hours 4"]),
                (0, 29, ["NEEDS_REVIEW breaks 4", "NEEDS_REVIEW young_hours 4"]),
            ],
            id="everything about someone of 16 needs review",
        ),
    ],
)
def test_what_each_break_leaves(
    born: date,
    own: Sequence[Span],
    vacancy: Span,
    outcomes: list[tuple[int, int, list[str]]],
) -> None:
    situation = sick_call(vacancy, [worker(born)], worked(*own))
    entry = solve(situation)
    (candidate,) = entry.candidates()
    assert [in_words(each) for each in candidate.outcomes] == outcomes
    assert (candidate in entry.feasible) == (outcomes[0][2] == [])


def test_overlap_is_a_reason_of_its_own() -> None:
    noon = "2026-11-04T12:00"
    employees = [worker(employee_id=name) for name in ("inside", "until", "over")]
    situation = sick_call(
        WEDNESDAY_NOON,
        employees,
        [
            *worked(("2026-11-04T13:00", "2026-11-04T16:00"), employee_id="inside"),
            *worked(("2026-11-04T08:00", noon), employee_id="until"),
            *worked(("2026-11-04T08:00", "2026-11-04T12:01"), employee_id="over"),
        ],
    )
    entry = solve(situation)
    assert entry.overlap == ("inside", "over")
    # Whoever finishes as the vacancy starts is free, and works 10 hours that day.
    (able,) = entry.feasible
    assert able.employee_id == "until"
    assert in_words(able.outcomes[0]) == (20, 60, [])
    with pytest.raises(ValidationError, match="overlapping shifts for employee 'over'"):
        situation.covered_by("over", 0)


def test_exactly_one_employee_can_cover() -> None:
    employees = [worker(employee_id=name) for name in ("busy", "tired", "able")]
    situation = sick_call(
        WEDNESDAY_NOON,
        employees,
        [
            *worked(("2026-11-04T10:00", "2026-11-04T15:00"), employee_id="busy"),
            *worked(("2026-11-05T04:00", "2026-11-05T08:00"), employee_id="tired"),
            *worked(("2026-11-05T05:00", "2026-11-05T09:00"), employee_id="able"),
        ],
    )
    entry = solve(situation)
    assert entry.bucket is Bucket.ONE
    assert [each.employee_id for each in entry.feasible] == ["able"]
    assert [each.employee_id for each in entry.blocked] == ["tired"]
    assert entry.overlap == ("busy",)


def test_a_break_of_two_hours_can_do_what_one_hour_cannot() -> None:
    situation = sick_call(("2026-11-04T08:00", "2026-11-04T18:00"), [worker(AGED_17)])
    assert who_can_cover(situation, BREAKS) == []
    assert who_can_cover(situation, [119]) == []
    assert who_can_cover(situation, [120]) == ["e1"]


def test_parameters_are_those_of_the_first_day_of_the_whole_rota() -> None:
    # The entries of gb.yaml start in 1998, so nothing applies to a colleague's shift
    # of the year before. Without it the vacancy alone could be judged.
    old = Rota(
        id="cover-001",
        employees=(SICK, worker(), worker(employee_id="e2")),
        shifts=worked(("1997-11-03T08:00", "1997-11-03T12:00"), employee_id="e2"),
    )
    (missed,) = worked(WEDNESDAY_NOON)
    situation = Situation(
        sick_employee_id=SICK.id, vacancy=working_interval(missed), rota=old
    )
    with pytest.raises(NotConfiguredError):
        list(what_is_found(situation, "e1", [0]))

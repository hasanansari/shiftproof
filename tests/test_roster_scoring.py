import json
from collections.abc import Mapping

import pytest

from shiftproof.model import Severity
from shiftproof.roster.answers import Roster, read_rosters
from shiftproof.roster.brief import Assignment, Brief
from shiftproof.roster.judge import RosterFailure
from shiftproof.roster.key import RosterCase, RosterKeyEntry, band_of
from shiftproof.roster.score import RosterScore, score_roster
from shiftproof.roster.summary import RosterReport, score_rosters
from shiftproof.scoring.answers import NoAnswer
from shiftproof.scoring.stats import wilson_interval
from tests.builders import open_week, rosters, worker

Entry = tuple[str, str, object]

# On Monday s01 and s02 overlap. s02 needs a break, and nobody can go from it to s03.
BRIEF = open_week(
    ("2026-11-02T09:00", "2026-11-02T15:00"),
    ("2026-11-02T12:00", "2026-11-02T20:30"),
    ("2026-11-03T06:00", "2026-11-03T12:00"),
    ("2026-11-04T09:00", "2026-11-04T15:00"),
    employees=[worker(employee_id="e01"), worker(employee_id="e02")],
)
LAWFUL: list[Entry] = [
    ("s01", "e01", 0),
    ("s02", "e02", 20),
    ("s03", "e01", 0),
    ("s04", "e02", 0),
]


def assigned(*entries: Entry) -> dict[str, object]:
    names = ("slot", "employee_id", "unpaid_break_minutes")
    return {"assignments": [dict(zip(names, each, strict=True)) for each in entries]}


def case_of(brief: Brief) -> RosterCase:
    slots, employees = len(brief.slots), len(brief.employees)
    reference = Roster.model_validate(assigned(*LAWFUL)).assignments
    key = RosterKeyEntry(
        id=brief.id,
        band=band_of(slots, employees),
        employees=employees,
        slots=slots,
        reference=reference,
    )
    return RosterCase(brief, key)


CASE = case_of(BRIEF)


def score(*entries: Entry) -> RosterScore:
    return score_roster(1, CASE, Roster.model_validate(assigned(*entries)))


def rules_found(scored: RosterScore) -> list[str]:
    return [f"{each.employee_id} {each.rule_id}" for each in scored.findings]


def test_every_slot_filled_lawfully_is_a_pass() -> None:
    scored = score(*LAWFUL)
    assert scored.passes()
    assert (scored.failure, scored.problems, scored.findings) == (None, {}, ())
    assert (scored.filled, scored.coverage(), scored.lawful) == (4, 1.0, True)


def test_a_finding_that_only_needs_review_fails_a_roster() -> None:
    # From Wednesday to Thursday are 28 hours, more than 24 and less than 35 (A19).
    mornings = [(f"2026-11-0{day}T10:00", f"2026-11-0{day}T14:00") for day in (2, 3, 4)]
    evenings = [
        (f"2026-11-0{day}T18:00", f"2026-11-0{day}T22:00") for day in range(5, 9)
    ]
    alone = [worker(employee_id="e01")]
    case = case_of(open_week(*mornings, *evenings, employees=alone))
    slots = [slot.id for slot in case.brief.slots]
    entries = assigned(*((slot, "e01", 0) for slot in slots))
    scored = score_roster(1, case, Roster.model_validate(entries))
    assert [each.severity for each in scored.findings] == [Severity.NEEDS_REVIEW]
    assert (scored.failure, scored.lawful) == (RosterFailure.UNLAWFUL, False)


def test_the_order_of_the_assignments_does_not_matter() -> None:
    backwards = score(*reversed(LAWFUL))
    assert backwards.passes()


FIRST, SECOND, THIRD, FOURTH = LAWFUL


@pytest.mark.parametrize(
    ("entries", "failure", "about", "filled"),
    [
        pytest.param(
            [*LAWFUL, ("s05", "e01", 0)],
            RosterFailure.UNKNOWN_SLOT,
            ("s05",),
            4,
            id="unknown slot",
        ),
        pytest.param(
            [*LAWFUL, ("s04", "e01", 0)],
            RosterFailure.REPEATED_SLOT,
            ("s04",),
            3,
            id="slot given to two employees",
        ),
        pytest.param(
            [*LAWFUL, FOURTH],
            RosterFailure.REPEATED_SLOT,
            ("s04",),
            3,
            id="the same entry twice",
        ),
        pytest.param(
            [FIRST, SECOND, THIRD, ("s04", "e03", 0)],
            RosterFailure.UNKNOWN_EMPLOYEE,
            ("e03",),
            3,
            id="unknown employee",
        ),
        pytest.param(
            [FIRST, ("s02", "e01", 20), THIRD, FOURTH],
            RosterFailure.OVERLAP,
            ("s01", "s02"),
            2,
            id="overlap",
        ),
        pytest.param(
            [FIRST, SECOND, FOURTH],
            RosterFailure.INCOMPLETE,
            ("s03",),
            3,
            id="empty slot",
        ),
    ],
)
def test_ways_to_fail_that_are_about_some_ids(
    entries: list[Entry], failure: RosterFailure, about: tuple[str, ...], filled: int
) -> None:
    scored = score(*entries)
    assert scored.failure is failure
    assert scored.problems == {failure: about}
    assert (scored.filled, scored.coverage()) == (filled, filled / 4)
    assert scored.findings == ()
    # A roster with a slot left empty can still be followed, and the others cannot.
    assert scored.lawful == (failure is RosterFailure.INCOMPLETE)


@pytest.mark.parametrize(
    ("entries", "found"),
    [
        pytest.param(
            [FIRST, ("s02", "e02", 19), THIRD, FOURTH], ["e02 breaks"], id="break"
        ),
        pytest.param(
            [FIRST, SECOND, ("s03", "e02", 0), FOURTH], ["e02 daily_rest"], id="rest"
        ),
    ],
)
def test_unlawful_roster_fills_everything_and_shows_what_is_found(
    entries: list[Entry], found: list[str]
) -> None:
    scored = score(*entries)
    assert scored.failure is RosterFailure.UNLAWFUL
    assert (scored.problems, scored.coverage()) == ({}, 1.0)
    assert not scored.lawful
    assert rules_found(scored) == found


def test_what_is_left_of_a_bad_answer_is_still_checked() -> None:
    """The rest between s02 and s03 is too short, whatever else is wrong."""
    scored = score(("s99", "e01", 0), SECOND, ("s03", "e02", 0))
    assert scored.failure is RosterFailure.UNKNOWN_SLOT
    assert rules_found(scored) == ["e02 daily_rest"]
    assert (scored.filled, scored.lawful) == (2, False)


def test_an_incomplete_roster_can_be_unlawful_too() -> None:
    scored = score(("s02", "e02", 0))
    assert scored.failure is RosterFailure.INCOMPLETE
    assert not scored.lawful


def test_the_first_kind_that_applies_is_the_failure() -> None:
    # Each step mends what the one before failed on and leaves the rest as it was.
    clash, no_break = ("s01", "e02", 0), ("s02", "e02", 0)
    steps: dict[RosterFailure, list[Entry]] = {
        RosterFailure.UNKNOWN_SLOT: [
            *(clash, no_break, ("s04", "e09", 0)),
            *(("s03", "e01", 0), ("s03", "e01", 0), ("s99", "e01", 0)),
        ],
        RosterFailure.REPEATED_SLOT: [
            *(clash, no_break, ("s04", "e09", 0)),
            *(("s03", "e01", 0), ("s03", "e01", 0)),
        ],
        RosterFailure.UNKNOWN_EMPLOYEE: [clash, no_break, ("s04", "e09", 0)],
        RosterFailure.OVERLAP: [clash, no_break],
        RosterFailure.INCOMPLETE: [no_break],
        RosterFailure.UNLAWFUL: [FIRST, no_break, THIRD, FOURTH],
    }
    assert [score(*entries).failure for entries in steps.values()] == [*steps]
    assert [RosterFailure.NO_ANSWER, *steps] == [*RosterFailure]


def answers(*runs: Mapping[str, object], **frame: object) -> bytes:
    return json.dumps({"runs": [{"cases": run} for run in runs]} | frame).encode()


def read(entry: object) -> object:
    (run,) = read_rosters(answers({"a": entry})).runs
    return run["a"]


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        pytest.param({}, "assignments: Field required", id="no assignments"),
        pytest.param(
            assigned(FIRST, SECOND, ("s03", "e01", 61)),
            "assignments.2.unpaid_break_minutes: Input should be less than or equal",
            id="break over an hour",
        ),
        pytest.param(
            assigned(FIRST, ("s02", "e02", "20")),
            "assignments.1.unpaid_break_minutes: Input should be a valid integer",
            id="break as text",
        ),
        pytest.param(
            assigned(("s01", "e01", -1)), "assignments.0.unpaid", id="less than none"
        ),
        pytest.param(
            assigned(("s01", "e01", True)), "assignments.0.unpaid", id="true as a break"
        ),
        pytest.param(
            {"assignments": [{"slot": "s01", "unpaid_break_minutes": 0}]},
            "assignments.0.employee_id: Field required",
            id="nobody named",
        ),
        pytest.param(
            {"assignments": {"s01": "e01"}}, "assignments: Input", id="not a list"
        ),
        pytest.param(
            assigned(FIRST) | {"notes": ""}, "notes: Extra inputs", id="unknown field"
        ),
        pytest.param(
            f"Here it is: {json.dumps(assigned(FIRST))}", "not one JSON obj", id="prose"
        ),
    ],
)
def test_one_malformed_part_makes_the_whole_answer_unreadable(
    entry: object, reason: str
) -> None:
    answer = read(entry)
    assert isinstance(answer, NoAnswer)
    assert answer.reason.startswith(reason)

    scored = score_roster(1, CASE, answer)
    assert scored.failure is RosterFailure.NO_ANSWER
    assert (scored.filled, scored.lawful, scored.findings) == (0, False, ())


@pytest.mark.parametrize("fence", ["{}", "```json\n{}\n```"], ids=["bare", "fenced"])
def test_a_whole_completion_is_read(fence: str) -> None:
    entry = assigned(FIRST) | {"explanation": "the rest are asleep"}
    assert read(fence.replace("{}", json.dumps(entry))) == Roster(
        assignments=(
            Assignment(slot="s01", employee_id="e01", unpaid_break_minutes=0),
        ),
        explanation="the rest are asleep",
    )


def renamed(case_id: str, slots: int = 4) -> RosterCase:
    brief = BRIEF.model_copy(update={"id": case_id, "slots": BRIEF.slots[:slots]})
    return case_of(brief)


FOUR_CASES = [renamed("a"), renamed("b"), renamed("c"), renamed("d", slots=2)]
RUN = {
    "a": assigned(*LAWFUL),
    "b": assigned(FIRST, ("s02", "e02", 0), THIRD, FOURTH),
    "c": assigned(FIRST, SECOND, THIRD),
    "d": "no idea",
}


def report(*runs: Mapping[str, object], **frame: object) -> RosterReport:
    return score_rosters(FOUR_CASES, read_rosters(answers(*runs, **frame)))


def test_counts_and_rates_of_a_run() -> None:
    total = report(RUN).all_runs.total
    assert (total.cases, total.passed.count, total.lawful.count) == (4, 1, 2)
    assert (total.passed.low, total.passed.high) == wilson_interval(1 / 4, 4)
    # The mean of 4/4, 4/4, 3/4 and 0/2, and not 11 of 14 slots.
    assert total.coverage == pytest.approx(11 / 16)
    failures = {kind: count for kind, count in total.failures.items() if count}
    assert failures == {
        RosterFailure.UNLAWFUL: 1,
        RosterFailure.INCOMPLETE: 1,
        RosterFailure.NO_ANSWER: 1,
    }


def test_every_number_is_given_for_each_band_as_well() -> None:
    cases = rosters(1, 1)
    loose = next(case for case in cases if case.key.band == "loose")
    run = {loose.id: {"assignments": loose.key.model_dump()["reference"]}}
    scores = score_rosters(cases, read_rosters(answers(run))).all_runs
    shown = {
        band.value: (
            tally.cases,
            tally.passed.count,
            tally.lawful.count,
            tally.coverage,
            tally.failures[RosterFailure.NO_ANSWER],
        )
        for band, tally in scores.by_band.items()
    }
    assert shown == {
        "loose": (1, 1, 1, 1.0, 0),
        "normal": (1, 0, 0, 0.0, 1),
        "tight": (1, 0, 0, 0.0, 1),
    }


def test_repeating_a_run_does_not_narrow_the_interval() -> None:
    once, thrice = report(RUN).all_runs.total, report(RUN, RUN, RUN).all_runs.total
    assert thrice.passed.attempts == 3 * once.passed.attempts
    assert thrice.passed.high == once.passed.high
    assert thrice.coverage == pytest.approx(once.coverage)


def test_runs_that_differ_give_pass_hat_k() -> None:
    scored = report(RUN, RUN | {"b": RUN["a"], "e": RUN["a"]})
    assert [run.total.passed.count for run in scored.runs] == [1, 2]
    assert scored.pass_hat_k == pytest.approx((1.5 / 4, 1 / 4))
    assert [(each.run, each.id) for each in scored.not_in_the_key] == [(2, "e")]
    assert [(each.run, each.key.id) for each in scored.failed_cases] == [
        *((1, name) for name in "bcd"),
        *((2, name) for name in "cd"),
    ]

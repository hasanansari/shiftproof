"""What the checker says about a filled week, before a model sees it."""

import re
from collections.abc import Iterator
from pathlib import Path
from random import Random

import pytest
from typer.testing import CliRunner

from shiftproof.cases.draws import pick, shuffled
from shiftproof.cli import app
from shiftproof.report import finding_line, render_rota
from shiftproof.roster.answers import Roster, read_roster
from shiftproof.roster.brief import Assignment, Brief
from shiftproof.roster.feedback import what_is_wrong
from shiftproof.roster.key import RosterCase
from shiftproof.roster.score import score_roster
from tests.builders import rosters
from tests.test_roster_scoring import BRIEF, LAWFUL, Entry, assigned

FIRST, SECOND, THIRD, FOURTH = LAWFUL
SHORT_NIGHT = (
    "VIOLATION e02 2026-11-02 daily_rest: longest rest in the 24 hours from a shift "
    "start is 9h30m, 11h required [Working Time Regulations 1998, reg. 10]"
)
NO_BREAK = (
    "VIOLATION e02 2026-11-02 breaks: 8h30m of working time, longest break 0m, "
    "20m required [Working Time Regulations 1998, reg. 12]"
)


def said_about(answer: object, brief: Brief = BRIEF) -> list[str]:
    said = what_is_wrong(brief, read_roster(answer))
    assert said is None or said.endswith("\n")
    return (said or "").splitlines()


def test_nothing_is_said_about_an_answer_that_passes() -> None:
    assert what_is_wrong(BRIEF, read_roster(assigned(*LAWFUL))) is None


@pytest.mark.parametrize(
    ("entries", "lines"),
    [
        pytest.param(
            [*LAWFUL, ("s99", "e01", 0), ("no\none", "e01", 0)],
            ["slots that do not exist: no one, s99"],
            id="unknown slots",
        ),
        pytest.param(
            [*LAWFUL, ("s04", "e01", 0)],
            ["slots given more than once: s04"],
            id="slot given twice",
        ),
        pytest.param(
            [FIRST, SECOND, THIRD, ("s04", "e77", 0)],
            ["employees that do not exist: e77"],
            id="unknown employee",
        ),
        pytest.param(
            [("s02", "e01", 20), FIRST, THIRD, FOURTH],
            ["e01 has s01 and s02, which overlap"],
            id="overlap",
        ),
        pytest.param(
            [FOURTH, SECOND], ["slots left empty: s01, s03"], id="slots left empty"
        ),
        pytest.param(
            [FIRST, ("s02", "e02", 0), ("s03", "e02", 0), FOURTH],
            [NO_BREAK, SHORT_NIGHT],
            id="findings",
        ),
        pytest.param(
            [("s02", "e02", 0), ("s03", "e02", 0), ("s09", "e01", 0), ("s01", "x", 0)],
            [
                "slots that do not exist: s09",
                "employees that do not exist: x",
                "slots left empty: s04",
                NO_BREAK,
                SHORT_NIGHT,
            ],
            id="problems come before findings",
        ),
    ],
)
def test_what_is_said(entries: list[Entry], lines: list[str]) -> None:
    assert said_about(assigned(*entries)) == lines


def test_an_answer_that_cannot_be_read_gets_the_reason() -> None:
    (said,) = said_about("e01 takes everything.")
    assert said.startswith("the answer could not be read: not one JSON object: ")
    (said,) = said_about(assigned(FIRST, ("s02", "e02", 61)))
    assert said == (
        "the answer could not be read: assignments.1.unpaid_break_minutes: "
        "Input should be less than or equal to 60"
    )


CASES = rosters(1, 3)


def without_breaks(case: RosterCase) -> Roster:
    return Roster(
        assignments=tuple(
            each.model_copy(update={"unpaid_break_minutes": 0})
            for each in case.key.reference
        )
    )


@pytest.mark.parametrize(
    ("case_id", "found", "more"),
    [("roster-007", 20, []), ("roster-005", 23, ["and 3 more"])],
)
def test_findings_are_the_first_20_lines_that_check_prints(
    case_id: str, found: int, more: list[str], tmp_path: Path
) -> None:
    case = next(case for case in CASES if case.id == case_id)
    roster = without_breaks(case)
    file = tmp_path / "rota.json"
    file.write_text(render_rota(case.brief.filled_by(roster.assignments)))
    printed = CliRunner().invoke(app, ["check", str(file)]).stdout.splitlines()
    *findings, summary = printed
    assert summary == f"{found} violations, 0 need review"
    said = what_is_wrong(case.brief, roster)
    assert said == "".join(f"{line}\n" for line in [*findings[:20], *more])


def test_overlaps_and_reasons_stop_after_20_lines_too() -> None:
    fullest = max(CASES, key=lambda case: case.key.slots).brief
    to_one = [(slot.id, "e01", 0) for slot in fullest.slots]
    overlaps = said_about(assigned(*to_one), fullest)
    assert (len(overlaps), overlaps[-1]) == (21, "and 72 more")

    nothing_named = {"assignments": [{"slot": slot.id} for slot in fullest.slots]}
    reasons = said_about(nothing_named, fullest)
    assert (len(reasons), reasons[-1]) == (21, "and 60 more")


def test_a_single_line_too_many_is_left_out_and_counted() -> None:
    without_a_break = {"slot": "s01", "employee_id": "e01"}
    reasons = said_about({"assignments": [without_a_break] * 21})
    assert (len(reasons), reasons[-1]) == (21, "and 1 more")


def wrong_answer(brief: Brief, random: Random) -> Roster:
    """Uses only half of the team and breaks under 10 minutes, and leaves out slots."""
    team = shuffled(brief.employees, random)[: len(brief.employees) // 2]
    return Roster(
        assignments=tuple(
            Assignment(
                slot=pick([slot.id, slot.id, slot.id, "s77"], random),
                employee_id=pick([*(each.id for each in team), "e88"], random),
                unpaid_break_minutes=pick(range(10), random),
            )
            for slot in brief.slots
            if random.random() < 0.6
        )
    )


def a_hundred_wrong_answers() -> Iterator[tuple[RosterCase, Roster]]:
    random = Random(7)
    for _ in range(100):
        case = pick(CASES, random)
        yield case, wrong_answer(case.brief, random)


def test_feedback_names_no_employee_and_no_break_that_the_answer_did_not() -> None:
    seen: set[int] = set()
    for case, roster in a_hundred_wrong_answers():
        said = what_is_wrong(case.brief, roster) or ""
        assert {*re.findall(r"\be\d\d\b", said)} <= {
            each.employee_id for each in roster.assignments
        }
        given = {
            (each.employee_id, each.unpaid_break_minutes) for each in roster.assignments
        }
        for employee_id, digits in re.findall(r"(e\d\d) \S+ breaks: .* (\d+)m,", said):
            # Ten minutes or more are the time between two slots on one day.
            assert int(digits) >= 10 or (employee_id, int(digits)) in given
            seen.add(int(digits))
    assert seen >= {*range(10)}


def test_only_findings_have_numbers_of_their_own() -> None:
    """How many slots are filled would tell a model how close it is."""
    for case, roster in a_hundred_wrong_answers():
        lines = (what_is_wrong(case.brief, roster) or "").splitlines()
        others = [
            line for line in lines if not re.match("VIOLATION|NEEDS_REVIEW", line)
        ]
        without_ids = re.sub(r"\b[es]\d\d\b", "", "\n".join(others))
        assert not re.search(
            r"\d", re.sub(r"^and \d+ more$", "", without_ids, flags=re.M)
        )


def test_feedback_is_given_exactly_when_the_scorer_fails_the_answer() -> None:
    right = [(case, Roster(assignments=case.key.reference)) for case in CASES]
    for case, roster in [*right, *a_hundred_wrong_answers()]:
        scored = score_roster(1, case, roster)
        said = what_is_wrong(case.brief, roster)
        assert (said is None) == scored.passes()
        found = [finding_line(finding) for finding in scored.findings[:20]]
        assert [line for line in (said or "").splitlines() if line in found] == found

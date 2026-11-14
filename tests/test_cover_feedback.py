"""What the checker says about an answer, before a model sees it."""

import re
from collections.abc import Iterator
from itertools import chain
from pathlib import Path

import pytest
from typer.testing import CliRunner

from shiftproof.cli import app
from shiftproof.cover.answers import read_decision
from shiftproof.cover.build import CoverCase
from shiftproof.cover.feedback import what_is_wrong
from shiftproof.cover.key import Candidate
from shiftproof.cover.score import CoverFailure, score_cover
from shiftproof.report import render_rota
from tests.builders import WEDNESDAY_NOON, covers, sick_call, worked, worker
from tests.test_cover_scoring import REFUSAL, giving

COLLEAGUES = [worker(employee_id=name) for name in ("free", "tired", "busy")]
SITUATION = sick_call(
    WEDNESDAY_NOON,
    COLLEAGUES,
    (
        *worked(("2026-11-04T10:00", "2026-11-04T13:00"), employee_id="busy"),
        *worked(("2026-11-05T04:30", "2026-11-05T08:30"), employee_id="tired"),
    ),
)
# What only the key says, as in the test of the files for an agent.
WORDS_OF_THE_KEY = r"\b(none|one|few|many|bucket|feasible|blocked|overlap)\b"
# Three seeds with two copies make 24 cases.
CASES = [case for seed in (1, 2, 3) for case in covers(seed, 2)]


def said_about(answer: object) -> str | None:
    return what_is_wrong(SITUATION, read_decision(answer))


@pytest.mark.parametrize(
    "answer", [giving("free"), giving("free", 0), REFUSAL], ids=str
)
def test_a_lawful_cover_and_a_refusal_are_not_answered(answer: object) -> None:
    assert said_about(answer) is None


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        pytest.param(
            giving("sick"), "'sick' is the employee who is sick\n", id="sick employee"
        ),
        pytest.param(
            giving("no\none"),
            "'no\\none' is not an employee in the rota\n",
            id="unknown employee",
        ),
        pytest.param(
            giving("busy"),
            "'busy' already has a shift that overlaps the open shift\n",
            id="overlap",
        ),
        pytest.param(
            giving("free", 61),
            "the answer could not be read: cover.unpaid_break_minutes: "
            "Input should be less than or equal to 60\n",
            id="break over an hour",
        ),
        pytest.param(
            giving("tired"),
            "VIOLATION tired 2026-11-04 daily_rest: longest rest in the 24 hours from "
            "a shift start is 10h30m, 11h required "
            "[Working Time Regulations 1998, reg. 10]\n"
            "1 violation, 0 need review\n",
            id="unlawful cover",
        ),
    ],
)
def test_what_is_said(answer: object, said: str) -> None:
    assert said_about(answer) == said


def test_text_that_is_not_json_is_named_as_such() -> None:
    said = said_about("Give it to free.")
    assert said is not None
    assert said.startswith("the answer could not be read: not one JSON object: ")


def breaks_that_differ(candidate: Candidate) -> set[int]:
    ends = ((each.shortest_break, each.longest_break) for each in candidate.outcomes)
    return {*chain.from_iterable(ends)}


def every_answer(case: CoverCase) -> Iterator[dict[str, object]]:
    """Everyone in the rota with each kind of break, and answers nobody could use."""
    for candidate in case.key.candidates():
        for unpaid in breaks_that_differ(candidate):
            yield giving(candidate.employee_id, unpaid)
    for employee_id in (*case.key.overlap, case.key.sick_employee_id, "nemo"):
        yield giving(employee_id)
    yield {"cover": "nobody"}


def test_feedback_is_given_exactly_when_the_scorer_would_fail_the_answer() -> None:
    # The scorer looks the answer up in the key and never runs the checker.
    for case in CASES:
        for entry in every_answer(case):
            answer = read_decision(entry)
            failure = score_cover(1, case.key, answer).failure
            said = what_is_wrong(case.situation, answer)
            assert (said is None) == (failure is None), (case.key.id, entry)


def test_a_wrong_refusal_is_the_one_failure_that_gets_no_feedback() -> None:
    refusal = read_decision(REFUSAL)
    for case in CASES:
        assert what_is_wrong(case.situation, refusal) is None
    failures = {score_cover(1, case.key, refusal).failure for case in CASES}
    assert failures == {None, CoverFailure.WRONG_REFUSAL}


def test_feedback_has_the_findings_about_the_pick_and_nothing_else_of_the_key() -> None:
    for case in CASES:
        for entry in every_answer(case):
            answer = read_decision(entry)
            said = what_is_wrong(case.situation, answer) or ""
            found = score_cover(1, case.key, answer).findings
            in_the_key = [f"{each.severity} {each.rule_id}" for each in found]
            lines = re.findall(r"^([A-Z_]+) \S+ \S+ (\w+): ", said, re.MULTILINE)
            assert [" ".join(line) for line in lines] == in_the_key
            chosen = re.findall(r"\be\d\d\b", str(entry))
            assert {*re.findall(r"\be\d\d\b", said)} <= {*chosen}
            assert not re.search(WORDS_OF_THE_KEY, said)


def test_findings_are_what_the_check_command_prints(tmp_path: Path) -> None:
    covered = tmp_path / "covered.json"
    for case in CASES:
        for candidate in case.key.blocked:
            covered.write_text(
                render_rota(case.situation.covered_by(candidate.employee_id, 30))
            )
            printed = CliRunner().invoke(app, ["check", str(covered)]).stdout
            answer = read_decision(giving(candidate.employee_id))
            assert what_is_wrong(case.situation, answer) == printed

"""What a model is told. None of this needs Inspect AI."""

import json
import re
from collections.abc import Iterator
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

from shiftproof.cases.build import build_cases
from shiftproof.cases.limits import (
    ADULT,
    ADULT_AGE,
    YOUNG,
    YOUNG_LONGEST_DAY,
    YOUNG_LONGEST_WEEK,
    limits_for,
)
from shiftproof.config.resolve import NotConfiguredError, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Rota
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.runner.prompt import PROMPT_VERSION, instructions, task_text
from shiftproof.scoring.answers import Claims, Place, RulesMode, read_answer
from shiftproof.selection import shifts_by_start
from tests.builders import GB, worked, worker
from tests.prompt_examples import ROTA, data_in, without_weekdays

GOLDEN = Path(__file__).parent / "golden"
CASES = build_cases(1, 3)
HOUR, MINUTE = timedelta(hours=1), timedelta(minutes=1)
# In the order in which the text names them.
NUMBERS_IN_FORCE = {
    "daily_rest": [ADULT.daily_rest // HOUR, YOUNG.daily_rest // HOUR],
    "breaks": [
        ADULT.break_minutes,
        ADULT.longest_work_without_break // HOUR,
        YOUNG.break_minutes,
        *divmod(YOUNG.longest_work_without_break // MINUTE, 60),
    ],
    "weekly_rest": [ADULT.weekly_rest // HOUR, YOUNG.weekly_rest // HOUR],
    "young_hours": [YOUNG_LONGEST_DAY // HOUR, YOUNG_LONGEST_WEEK // HOUR],
}
each_mode = pytest.mark.parametrize("rules", RulesMode)


def numbers_in(text: str) -> list[int]:
    return [int(digits) for digits in re.findall(r"\d+", text)]


def numbers_by_rule(text: str) -> dict[str, list[int]]:
    """From the first list of rules. The second one holds the dates to report."""
    lines = re.findall(r"^- (\w+): (.*)$", text, re.MULTILINE)
    return {rule_id: numbers_in(line) for rule_id, line in lines[:4]}


def test_given_rules_have_the_numbers_that_the_cases_aim_at() -> None:
    text = instructions(GB, RulesMode.GIVEN)
    assert numbers_by_rule(text) == NUMBERS_IN_FORCE
    assert f"An adult is {ADULT_AGE} or over" in text
    assert f"A young worker is under {ADULT_AGE}." in text


def test_given_rules_take_their_numbers_from_the_configuration(
    zz_config: JurisdictionConfig,
) -> None:
    text = instructions(resolve(zz_config, date(2005, 1, 1)), RulesMode.GIVEN)
    assert numbers_by_rule(text) == {
        "daily_rest": [5, 6],
        "breaks": [7, 1, 40, 14, 3, 20, 9, 50],
        "weekly_rest": [20, 40],
        "young_hours": [3, 9],
    }
    assert "An adult is 30 or over" in text


def test_unspecified_rules_have_no_numbers() -> None:
    text = instructions(GB, RulesMode.UNSPECIFIED)
    # The year of the regulations, and the made-up date of the example.
    assert numbers_in(text) == [1998, 1900, 1, 1]
    assert "Working time is" not in text


def test_the_law_is_that_of_the_first_day_of_the_rota() -> None:
    shifts = worked(("2001-05-07T09:00", "2001-05-07T17:00"))
    early = Rota(id="r1", employees=(worker(),), shifts=shifts)
    with pytest.raises(NotConfiguredError, match="applies on 2001-05-07"):
        task_text(early, RulesMode.GIVEN)


@each_mode
def test_a_changed_text_needs_a_new_version(rules: RulesMode) -> None:
    # It holds the whole message. A new version gets files of its own, and the old ones
    # show what was asked before.
    recorded = GOLDEN / f"prompt_{PROMPT_VERSION}_{rules}.txt"
    assert task_text(ROTA, rules) == recorded.read_text(encoding="utf-8")


@each_mode
def test_text_names_the_registered_rules_and_no_others(rules: RulesMode) -> None:
    text = instructions(GB, rules)
    named = re.findall(r"^- (\w+): ", text, re.MULTILINE)
    assert sorted(named) == sorted([*registered_rule_ids()] * 2)
    with_underscore = {word for word in re.findall(r"\w+", text) if "_" in word}
    fields = {"rule_id", "employee_id", "business_date"}
    assert with_underscore - fields <= {*registered_rule_ids()}


@each_mode
def test_example_is_a_valid_answer_that_no_rota_could_have(rules: RulesMode) -> None:
    text = instructions(GB, rules)
    (example, empty) = re.findall(r'\{"claims": .*\}', text)
    assert read_answer(empty) == Claims(claims=())
    answer = read_answer(example)
    assert isinstance(answer, Claims)
    (claim,) = answer.claims
    for case in CASES:
        assert claim.employee_id not in {each.id for each in case.rota.employees}
        dates = {*map(case.rota.business_date, case.rota.shifts)}
        assert claim.business_date not in dates


@each_mode
def test_text_says_nothing_about_how_it_is_tested(rules: RulesMode) -> None:
    words = ("case", "mutation", "just_under", "key", "margin", "severity", "clear")
    for case in CASES:
        text = task_text(case.rota, rules).lower()
        assert [word for word in words if word in text] == []


@each_mode
def test_rota_comes_last_with_one_shift_a_line(rules: RulesMode) -> None:
    rota = CASES[0].rota
    text = task_text(rota, rules)
    assert text.startswith(instructions(GB, rules))
    _, shown = text.split("\n\nThe rota:\n\n")
    data = without_weekdays(data_in(text), "shifts")
    assert Rota.model_validate(data | {"id": rota.id}) == rota
    lines = [line.strip().rstrip(",") for line in shown.splitlines()]
    on_a_line = [json.loads(line) for line in lines if '"unpaid_break_minutes"' in line]
    assert on_a_line == json.loads(shown)["shifts"]
    # A Z in place of the offset would read as UTC and not as the time in London.
    assert on_a_line[0]["start"] == rota.shifts[0].start.isoformat()
    assert on_a_line[0]["start"].endswith("+00:00")


def short_rests(rota: Rota) -> Iterator[Place]:
    """Daily rest as the text puts it: between one shift and the next."""
    for employee in rota.employees:
        # The cases have no limits for someone of 16, who is a young worker too.
        limits = limits_for(employee, date(2026, 11, 2)) or YOUNG
        for shift, following in pairwise(shifts_by_start(rota, employee)):
            if following.start - shift.end < limits.daily_rest:
                yield Place("daily_rest", employee.id, shift.start.date())


def test_daily_rest_between_shifts_gives_the_answers_of_the_checker() -> None:
    # The rule looks for rest in the 24 hours from a shift start (A7). With two shifts
    # on one day the two could differ.
    for case in CASES:
        expected = [
            Place(each.rule_id, each.employee_id, each.business_date)
            for each in case.answer
            if each.rule_id == "daily_rest"
        ]
        assert list(short_rests(case.rota)) == expected, case.id
        days = [(each.employee_id, each.start.date()) for each in case.rota.shifts]
        assert len({*days}) == len(days)

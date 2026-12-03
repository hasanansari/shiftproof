"""What a model is told about an open week. None of this needs Inspect AI."""

import json
import re
from datetime import date
from pathlib import Path

import pytest

from shiftproof.config.resolve import NotConfiguredError, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import Period
from shiftproof.roster.answers import Roster, read_roster
from shiftproof.roster.brief import Brief, Slot
from shiftproof.roster.feedback import what_is_wrong
from shiftproof.runner import cover_prompt, prompt
from shiftproof.runner.roster_prompt import (
    PROMPT_VERSION,
    feedback_text,
    instructions,
    task_text,
)
from shiftproof.scoring.answers import RulesMode
from tests.builders import GB, local, rosters, worker
from tests.prompt_examples import WEEK, data_in, without_weekdays
from tests.test_prompt import NUMBERS_IN_FORCE, numbers_by_rule, numbers_in

GOLDEN = Path(__file__).parent / "golden"
CASES = [case for seed in (1, 2, 3) for case in rosters(seed, 3)]
each_mode = pytest.mark.parametrize("rules", RulesMode)


@each_mode
def test_rules_are_word_for_word_those_of_the_other_suites(rules: RulesMode) -> None:
    text = instructions(GB, rules)
    rules_of_all, further = (
        prompt.rules_text(GB, rules),
        prompt.further_readings(GB, rules),
    )
    assert rules_of_all in prompt.instructions(GB, rules)
    for shared in (rules_of_all, further):
        assert shared in cover_prompt.instructions(GB, rules)
        assert shared in text


def test_numbers_come_from_the_configuration(zz_config: JurisdictionConfig) -> None:
    in_force = instructions(GB, RulesMode.GIVEN)
    assert numbers_by_rule(in_force) == NUMBERS_IN_FORCE
    other = instructions(resolve(zz_config, date(2005, 1, 1)), RulesMode.GIVEN)
    assert numbers_by_rule(other)["daily_rest"] == [5, 6]
    assert "so it is at least 25 hours." in other


def test_unspecified_rules_have_no_numbers() -> None:
    text = instructions(GB, RulesMode.UNSPECIFIED)
    # The year of the regulations, the range of a break and the example.
    assert numbers_in(text) == [1998, 0, LONGEST_BREAK, 30]


@each_mode
def test_a_changed_text_needs_a_new_version(rules: RulesMode) -> None:
    recorded = GOLDEN / f"roster_prompt_{PROMPT_VERSION}_{rules}.txt"
    assert task_text(WEEK, rules) == recorded.read_text(encoding="utf-8")


@each_mode
def test_example_is_a_valid_answer_that_no_week_could_have(rules: RulesMode) -> None:
    (example,) = re.findall(r'\{"assignments": .*\}', instructions(GB, rules))
    answer = read_roster(example)
    assert isinstance(answer, Roster)
    (assignment,) = answer.assignments
    for case in CASES:
        assert assignment.slot not in {slot.id for slot in case.brief.slots}
        team = {each.id for each in case.brief.employees}
        assert assignment.employee_id not in team


@each_mode
def test_text_says_nothing_about_how_it_is_tested(rules: RulesMode) -> None:
    of_the_set = r"band|loose|normal|tight|key|reference|case|mutation|attempt|cover"
    how_hard = r"hard|eas[yi]|difficult|simple|ways|several|many|few|only one|solution"
    words = re.compile(f"{of_the_set}|{how_hard}")
    for case in CASES:
        text = task_text(case.brief, rules)
        assert words.findall(text.lower()) == []
        assert case.id not in text


@each_mode
def test_text_says_that_every_slot_can_be_filled(rules: RulesMode) -> None:
    assert "A lawful assignment of every slot exists." in instructions(GB, rules)


@each_mode
def test_the_week_comes_last_with_one_slot_a_line(rules: RulesMode) -> None:
    for case in CASES:
        text = task_text(case.brief, rules)
        head, shown = text.split("\n\nThe week, the employees and the slots:\n\n")
        assert head == instructions(GB, rules)
        data = without_weekdays(data_in(text), "slots")
        assert Brief.model_validate(data | {"id": case.id}) == case.brief
        lines = [line.strip().rstrip(",") for line in shown.splitlines()]
        slots = [json.loads(line) for line in lines if line.startswith('{"id": "s')]
        assert slots == json.loads(shown)["slots"]
        # A Z in place of the offset would read as UTC and not as the time in London.
        assert all(slot["start"].endswith("+00:00") for slot in slots)


def test_the_law_is_that_of_the_first_day_with_a_slot() -> None:
    later, first = (
        Slot(id=f"s0{day}", start=local(f"{date}T09:00"), end=local(f"{date}T17:00"))
        for day, date in ((1, "2026-11-02"), (2, "2001-05-07"))
    )
    brief = Brief(
        id="r1",
        timezone="Europe/London",
        period=Period(start=date(2001, 5, 1), end=date(2026, 11, 8)),
        employees=(worker(),),
        slots=(later, first),
    )
    with pytest.raises(NotConfiguredError, match="applies on 2001-05-07"):
        task_text(brief, RulesMode.GIVEN)


def test_feedback_message_is_recorded_with_the_version_of_the_prompt() -> None:
    # roster-004 of the set in the README, with four changes to a lawful answer.
    case = next(case for case in CASES if case.id == "roster-004")
    given = {each.slot: each for each in case.key.reference}
    del given["s19"]
    given["s02"] = given["s02"].model_copy(update={"unpaid_break_minutes": 10})
    given["s10"] = given["s10"].model_copy(update={"employee_id": "e01"})
    given["s20"] = given["s20"].model_copy(update={"employee_id": "e03"})
    said = what_is_wrong(case.brief, Roster(assignments=tuple(given.values())))
    assert said
    recorded = GOLDEN / f"roster_feedback_{PROMPT_VERSION}.txt"
    assert feedback_text(said) + "\n" == recorded.read_text(encoding="utf-8")


def test_design_quotes_the_recorded_feedback() -> None:
    design = GOLDEN.parents[1] / "docs" / "DESIGN.md"
    recorded = GOLDEN / f"roster_feedback_{PROMPT_VERSION}.txt"
    quoted = f"```text\n{recorded.read_text(encoding='utf-8')}```\n"
    assert quoted in design.read_text(encoding="utf-8")

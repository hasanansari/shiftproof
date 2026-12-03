"""What a model is told about a sick call. None of this needs Inspect AI."""

import re
from collections.abc import Iterator, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from shiftproof.cases.limits import ADULT, YOUNG
from shiftproof.config.resolve import NotConfiguredError, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.cover.answers import Decision, read_decision
from shiftproof.cover.feedback import what_is_wrong
from shiftproof.cover.key import Candidate
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.intervals import Interval, longest_free_stretch, working_interval
from shiftproof.model import Rota, Shift
from shiftproof.runner import prompt
from shiftproof.runner.cover_prompt import (
    PROMPT_VERSION,
    feedback_text,
    instructions,
    task_text,
)
from shiftproof.scoring.answers import RulesMode
from tests.builders import GB, covers, worked, worker
from tests.prompt_examples import SICK_CALL, data_in, without_weekdays
from tests.test_cover_scoring import giving
from tests.test_prompt import numbers_by_rule, numbers_in

GOLDEN = Path(__file__).parent / "golden"
CASES = [case for seed in (1, 2, 3) for case in covers(seed, 2)]
HOUR = timedelta(hours=1)
each_mode = pytest.mark.parametrize("rules", RulesMode)


def further_readings(text: str) -> list[int]:
    """The numbers in the part that Suite A does not have."""
    _, _, after = text.partition("two more things matter:")
    readings, _, _ = after.partition("The cover has")
    return numbers_in(readings)


@each_mode
def test_rules_are_word_for_word_those_of_suite_a(rules: RulesMode) -> None:
    shared = prompt.rules_text(GB, rules)
    assert shared in prompt.instructions(GB, rules)
    assert shared in instructions(GB, rules)


def test_further_readings_have_the_limits_in_force() -> None:
    text = instructions(GB, RulesMode.GIVEN)
    weekly_on_top_of_daily = (ADULT.weekly_rest + ADULT.daily_rest) // HOUR
    assert further_readings(text) == [24, weekly_on_top_of_daily]


def test_numbers_come_from_the_configuration(zz_config: JurisdictionConfig) -> None:
    text = instructions(resolve(zz_config, date(2005, 1, 1)), RulesMode.GIVEN)
    assert numbers_by_rule(text)["daily_rest"] == [5, 6]
    assert numbers_by_rule(text)["weekly_rest"] == [20, 40]
    assert further_readings(text) == [24, 25]


def test_unspecified_rules_have_no_numbers() -> None:
    text = instructions(GB, RulesMode.UNSPECIFIED)
    # The year of the regulations, the range of a break and the example.
    assert numbers_in(text) == [1998, 0, LONGEST_BREAK, 30]


@each_mode
def test_a_changed_text_needs_a_new_version(rules: RulesMode) -> None:
    recorded = GOLDEN / f"cover_prompt_{PROMPT_VERSION}_{rules}.txt"
    assert task_text(SICK_CALL, rules) == recorded.read_text(encoding="utf-8")


@each_mode
def test_example_is_a_valid_answer_that_no_rota_could_have(rules: RulesMode) -> None:
    (example, nobody) = re.findall(r'\{"cover": .*\}', instructions(GB, rules))
    assert read_decision(nobody) == Decision(cover=None)
    answer = read_decision(example)
    assert isinstance(answer, Decision)
    assert answer.cover
    for case in CASES:
        ids = {each.id for each in case.situation.rota.employees}
        assert answer.cover.employee_id not in ids


@each_mode
def test_text_says_nothing_about_how_it_is_tested(rules: RulesMode) -> None:
    words = ("bucket", "key", "case", "mutation", "feasible", "severity", "attempt")
    for case in CASES:
        text = task_text(case.situation, rules).lower()
        assert [word for word in words if word in text] == []
        assert case.key.id not in text


@each_mode
def test_situation_comes_after_the_instructions(rules: RulesMode) -> None:
    for case in CASES:
        situation = case.situation
        text = task_text(situation, rules)
        assert text.startswith(instructions(GB, rules) + "\n\n")
        facts = text.removeprefix(instructions(GB, rules))
        sick, start, end = re.findall(
            r"who is sick: (\S+)\n.*from (\S+) to (\S+)", facts
        )[0]
        vacancy = Interval(
            start=datetime.fromisoformat(start), end=datetime.fromisoformat(end)
        )
        assert (sick, vacancy) == (situation.sick_employee_id, situation.vacancy)
        assert start.endswith("+00:00")
        assert "\n\nThe rota without the open shift:\n\n{" in facts
        data = without_weekdays(data_in(text), "shifts")
        assert Rota.model_validate(data | {"id": situation.rota.id}) == situation.rota


def test_the_law_is_that_of_the_first_day_with_the_open_shift() -> None:
    (missed,) = worked(("2001-05-07T09:00", "2001-05-07T17:00"))
    later = worked(("2026-11-02T09:00", "2026-11-02T17:00"))
    rota = Rota(id="r1", employees=(worker(),), shifts=later)
    situation = Situation(
        sick_employee_id="e1", vacancy=working_interval(missed), rota=rota
    )
    with pytest.raises(NotConfiguredError, match="applies on 2001-05-07"):
        task_text(situation, RulesMode.GIVEN)


def rests_as_the_text_puts_it(shifts: Sequence[Shift]) -> Iterator[timedelta]:
    """Until the next shift, or the longest in 24 hours if a day has two shifts."""
    days = [shift.start.date() for shift in shifts]
    busy = [working_interval(shift) for shift in shifts]
    for number, (shift, on) in enumerate(zip(shifts, days, strict=True)):
        window = Interval(start=shift.start, end=shift.start + 24 * HOUR)
        following = [later.start - shift.end for later in shifts[number + 1 :][:1]]
        has_two = days.count(on) > 1
        yield from [longest_free_stretch(window, busy)] if has_two else following


def is_rested(situation: Situation, candidate: Candidate, unpaid: int) -> bool:
    covered = situation.covered_by(candidate.employee_id, unpaid)
    own = [each for each in covered.shifts if each.employee_id == candidate.employee_id]
    # The generator makes the first two employees young.
    is_young = candidate.employee_id in ("e01", "e02")
    needed = (YOUNG if is_young else ADULT).daily_rest
    own.sort(key=lambda shift: shift.start)
    return all(rest >= needed for rest in rests_as_the_text_puts_it(own))


def test_daily_rest_as_the_text_puts_it_agrees_with_the_key() -> None:
    for case in CASES:
        for candidate in case.key.candidates():
            found = {each.rule_id for each in candidate.outcomes[0].findings}
            rested = is_rested(case.situation, candidate, 30)
            assert rested == ("daily_rest" not in found), case.key.id


def test_feedback_message_is_recorded_with_the_version_of_the_prompt() -> None:
    # Without 20 minutes of break this cover is a violation, and it needs review anyway.
    situation = covers(1, 1)[1].situation
    said = what_is_wrong(situation, read_decision(giving("e06", 10)))
    assert said
    recorded = GOLDEN / f"cover_feedback_{PROMPT_VERSION}.txt"
    assert feedback_text(said) + "\n" == recorded.read_text(encoding="utf-8")


def test_design_quotes_the_recorded_feedback() -> None:
    design = GOLDEN.parents[1] / "docs" / "DESIGN.md"
    recorded = GOLDEN / f"cover_feedback_{PROMPT_VERSION}.txt"
    quoted = f"```text\n{recorded.read_text(encoding='utf-8')}```\n"
    assert quoted in design.read_text(encoding="utf-8")

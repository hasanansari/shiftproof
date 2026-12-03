"""All suites say which weekday a date is, and nothing else changed with version 2."""

import re
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

from shiftproof.cases.build import build_cases
from shiftproof.model import Rota
from shiftproof.runner import cover_prompt, prompt, roster_prompt
from shiftproof.scoring.answers import RulesMode
from tests.builders import covers, rosters, worked, worker
from tests.prompt_examples import (
    ROTA,
    SICK_CALL,
    WEEK,
    data_in,
    entries_in,
    weekday_by_counting,
)

GOLDEN = Path(__file__).parent / "golden"
GIVEN = RulesMode.GIVEN
OPEN_SHIFT = re.compile(r"^The open shift: (\w+), from (\S+) to \S+$", re.MULTILINE)
SHIFT_OVER_MIDNIGHT = ("2026-11-08T22:00:00+00:00", "2026-11-09T06:00:00+00:00")


class Messages(NamedTuple):
    # What the entries with a weekday are called.
    entries: str
    by_hand: str
    generated: list[str]


def of_suite_a() -> Messages:
    cases = [case for seed in (1, 2, 3) for case in build_cases(seed, 3)]
    texts = [prompt.task_text(case.rota, GIVEN) for case in cases]
    return Messages("shifts", prompt.task_text(ROTA, GIVEN), texts)


def of_suite_b() -> Messages:
    cases = [case for seed in (1, 2, 3) for case in covers(seed, 2)]
    texts = [cover_prompt.task_text(case.situation, GIVEN) for case in cases]
    return Messages("shifts", cover_prompt.task_text(SICK_CALL, GIVEN), texts)


def of_suite_c() -> Messages:
    cases = [case for seed in (1, 2, 3) for case in rosters(seed, 3)]
    texts = [roster_prompt.task_text(case.brief, GIVEN) for case in cases]
    return Messages("slots", roster_prompt.task_text(WEEK, GIVEN), texts)


@pytest.fixture(scope="module", params=[of_suite_a, of_suite_b, of_suite_c])
def messages(request: pytest.FixtureRequest) -> Messages:
    made: Messages = request.param()
    return made


def days_shown(message: str, entries: str) -> list[tuple[str, date]]:
    """Each weekday in the data, with the date that stands next to it."""
    data = data_in(message)
    period = data["period"]
    assert isinstance(period, dict)
    ends = [
        (period[f"{end}_day"], date.fromisoformat(period[end]))
        for end in ("start", "end")
    ]
    starts = [
        (str(entry["day"]), datetime.fromisoformat(str(entry["start"])).date())
        for entry in entries_in(data, entries)
    ]
    of_the_open_shift = [
        (day, datetime.fromisoformat(start).date())
        for day, start in OPEN_SHIFT.findall(message)
    ]
    return [*ends, *starts, *of_the_open_shift]


def test_every_date_has_its_weekday_in_every_case(messages: Messages) -> None:
    assert messages.generated
    for message in (messages.by_hand, *messages.generated):
        shown = days_shown(message, messages.entries)
        assert shown == [(weekday_by_counting(day), day) for _, day in shown]


def test_a_shift_over_midnight_has_the_day_on_which_it_starts(
    messages: Messages,
) -> None:
    start, end = SHIFT_OVER_MIDNIGHT
    assert f'"day": "Sunday", "start": "{start}", "end": "{end}"' in messages.by_hand


def test_a_new_week_begins_between_8_and_9_november(messages: Messages) -> None:
    shown = days_shown(messages.by_hand, messages.entries)
    assert ("Sunday", date(2026, 11, 8)) in shown
    assert ("Monday", date(2026, 11, 9)) in shown


def test_the_open_shift_has_a_weekday_too() -> None:
    _, by_hand, generated = of_suite_b()
    start, end = SHIFT_OVER_MIDNIGHT
    assert f"\nThe open shift: Sunday, from {start} to {end}\n" in by_hand
    for message in generated:
        assert len(OPEN_SHIFT.findall(message)) == 1


def test_the_day_is_that_of_the_local_date() -> None:
    # Half past midnight on a Monday in London, although the offset given says Sunday.
    (shift,) = worked(("2026-07-06T00:30", "2026-07-06T08:30"))
    given_in_utc = shift.model_copy(
        update={"start": datetime.fromisoformat("2026-07-05T23:30:00+00:00")}
    )
    rota = Rota(id="r1", employees=(worker(),), shifts=(given_in_utc,))
    (shown,) = entries_in(data_in(prompt.task_text(rota, GIVEN)), "shifts")
    assert (shown["day"], shown["start"]) == ("Monday", "2026-07-05T23:30:00+00:00")
    assert rota.business_date(given_in_utc) == date(2026, 7, 6)


def test_a_rota_without_a_period_has_no_weekdays_for_it() -> None:
    rota = ROTA.model_copy(update={"period": None})
    assert data_in(prompt.task_text(rota, GIVEN))["period"] is None


@pytest.mark.parametrize("rules", RulesMode)
@pytest.mark.parametrize("name", ["prompt", "cover_prompt", "roster_prompt"])
def test_version_2_kept_the_instructions_word_for_word(
    name: str, rules: RulesMode
) -> None:
    first, second = (
        (GOLDEN / f"{name}_{version}_{rules}.txt").read_text(encoding="utf-8")
        for version in ("v1", "v2")
    )
    assert first.endswith("Reply with the object and nothing else.\n")
    assert second.startswith(f"{first}\nThe ")

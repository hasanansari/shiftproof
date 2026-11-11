from datetime import UTC, date, datetime, timedelta
from random import Random

import pytest

from shiftproof.cases.shifts import (
    ADULT_TERMS,
    YOUNG_TERMS,
    Opening,
    WorkTerms,
    draw_shift,
    opening_on,
)
from shiftproof.intervals import Interval
from tests.builders import LONDON, local

HOUR = timedelta(hours=1)
TUESDAY = date(2026, 11, 3)


class Highest(Random):
    """Draws the last of the options every time."""

    def random(self) -> float:
        return 1 - 2**-53


def between(start: str, end: str) -> Interval:
    return Interval(start=local(start), end=local(end))


def test_opening_leaves_the_rest_on_both_sides() -> None:
    free = between("2026-11-02T20:01", "2026-11-04T07:29")
    opening = opening_on(TUESDAY, LONDON, free, 11 * HOUR)
    assert opening.window == between("2026-11-03T07:01", "2026-11-03T20:29")
    assert opening.starts_after_rest


def test_opening_is_the_daytime_when_the_rest_is_over_by_then() -> None:
    free = between("2026-11-02T19:00", "2026-11-04T09:00")
    opening = opening_on(TUESDAY, LONDON, free, 11 * HOUR)
    assert opening.window == between("2026-11-03T06:00", "2026-11-03T22:00")
    assert not opening.starts_after_rest


@pytest.mark.parametrize("terms", [ADULT_TERMS, YOUNG_TERMS], ids=["adult", "young"])
def test_shift_fits_in_a_narrow_opening(terms: WorkTerms) -> None:
    window = between("2026-11-03T10:00", "2026-11-03T17:00")
    random = Random(0)
    for _ in range(300):
        opening = Opening(window, LONDON, starts_after_rest=True)
        shift = draw_shift("e1", terms, opening, random)
        assert window.start <= shift.start < shift.end <= window.end


def test_last_option_ends_the_shift_with_the_opening() -> None:
    opening = Opening(between("2026-11-03T06:00", "2026-11-03T22:00"), LONDON, False)
    shift = draw_shift("e1", ADULT_TERMS, opening, Highest())
    # The shortest work there is, and the longest break that is allowed with it.
    assert shift.end - shift.start == 3 * HOUR + timedelta(minutes=45)
    assert shift.unpaid_break_minutes == 45
    assert shift.end == datetime(2026, 11, 3, 22, tzinfo=UTC)


@pytest.mark.parametrize(
    ("terms", "working_days", "minutes"),
    [
        pytest.param(ADULT_TERMS, 5, 570, id="adult, 47h30 in 5 days"),
        pytest.param(ADULT_TERMS, 6, 480, id="adult, 48 hours in 6 days"),
        pytest.param(YOUNG_TERMS, 5, 480, id="young, 40 hours in 5 days"),
    ],
)
def test_longest_day_keeps_the_week_within_its_limit(
    terms: WorkTerms, working_days: int, minutes: int
) -> None:
    assert terms.spread_over(working_days).longest_day == minutes

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from shiftproof.intervals import (
    Interval,
    clip,
    contains,
    free_stretches,
    longest_free_stretch,
    overlap,
    window_from,
    working_interval,
)
from shiftproof.model import Shift
from tests.builders import worked

LONDON = ZoneInfo("Europe/London")
EIGHT_HOURS = timedelta(hours=8)


def hours(start: int, end: int) -> Interval:
    return Interval(
        start=datetime.fromisoformat(f"2026-11-02T{start:02}:00Z"),
        end=datetime.fromisoformat(f"2026-11-02T{end:02}:00Z"),
    )


WINDOW = hours(6, 18)


def test_working_interval_includes_the_unpaid_break() -> None:
    day = hours(9, 17)
    shift = Shift(
        employee_id="e1", start=day.start, end=day.end, unpaid_break_minutes=60
    )
    assert working_interval(shift) == day


@pytest.mark.parametrize(
    ("interval", "clipped"),
    [
        pytest.param(hours(9, 17), hours(9, 17), id="inside"),
        pytest.param(hours(4, 9), hours(6, 9), id="starts before"),
        pytest.param(hours(9, 20), hours(9, 18), id="ends after"),
        pytest.param(hours(4, 20), WINDOW, id="covers"),
        pytest.param(hours(1, 4), hours(6, 6), id="all before"),
        pytest.param(hours(19, 22), hours(18, 18), id="all after"),
    ],
)
def test_clip(interval: Interval, clipped: Interval) -> None:
    assert clip(interval, WINDOW) == clipped


@pytest.mark.parametrize(
    ("busy", "free_hours"),
    [
        pytest.param([], 12, id="nothing busy"),
        pytest.param([hours(4, 20)], 0, id="busy throughout"),
        pytest.param([hours(9, 17)], 3, id="longest before"),
        pytest.param([hours(7, 11)], 7, id="longest after"),
        pytest.param([hours(4, 8), hours(13, 20)], 5, id="longest between"),
        pytest.param([hours(14, 16), hours(7, 9)], 5, id="given out of order"),
        pytest.param([hours(7, 15), hours(8, 9)], 3, id="one inside another"),
        pytest.param([hours(1, 4), hours(19, 22)], 12, id="busy only outside"),
    ],
)
def test_longest_free_stretch(busy: list[Interval], free_hours: int) -> None:
    assert longest_free_stretch(WINDOW, busy) == timedelta(hours=free_hours)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param("2026-03-28T12:00+00:00", "2026-03-29T13:00+01:00", id="spring"),
        pytest.param("2026-10-24T12:00+01:00", "2026-10-25T11:00+00:00", id="autumn"),
    ],
)
def test_window_over_a_clock_change_lasts_real_hours(start: str, end: str) -> None:
    window = window_from(datetime.fromisoformat(start), timedelta(hours=24))
    assert window.end == datetime.fromisoformat(end)


@pytest.mark.parametrize(
    ("finish", "start", "real_hours"),
    [
        pytest.param(
            datetime(2026, 3, 28, 22, tzinfo=LONDON),
            datetime(2026, 3, 29, 7, tzinfo=LONDON),
            8,
            id="spring, 9h by the clock",
        ),
        pytest.param(
            datetime(2026, 10, 24, 23, tzinfo=LONDON),
            datetime(2026, 10, 25, 7, tzinfo=LONDON),
            9,
            id="autumn, 8h by the clock",
        ),
    ],
)
def test_rest_over_a_clock_change_is_real_hours(
    finish: datetime, start: datetime, real_hours: int
) -> None:
    late = Interval(start=finish - EIGHT_HOURS, end=finish)
    early = Interval(start=start, end=start + EIGHT_HOURS)
    window = window_from(late.start, timedelta(hours=24))
    assert longest_free_stretch(window, [late, early]) == timedelta(hours=real_hours)


def test_free_stretches_are_whole_and_open_at_both_ends() -> None:
    first, second = worked(
        ("2026-11-02T09:00", "2026-11-02T17:00"),
        ("2026-11-05T09:00", "2026-11-05T17:00"),
    )
    before, between, after = free_stretches([first, second])
    assert before.end == first.start
    assert between == Interval(start=first.end, end=second.start)
    assert after.start == second.end
    assert min(before.length(), after.length()) > timedelta(days=365)


def test_without_shifts_all_time_is_one_free_stretch() -> None:
    (stretch,) = free_stretches([])
    assert overlap(stretch, WINDOW)


@pytest.mark.parametrize(
    ("inner", "expected"),
    [
        pytest.param(WINDOW, True, id="the same interval"),
        pytest.param(hours(9, 10), True, id="inside"),
        pytest.param(hours(5, 10), False, id="starts earlier"),
        pytest.param(hours(9, 19), False, id="ends later"),
    ],
)
def test_contained_interval_may_share_an_edge(inner: Interval, expected: bool) -> None:
    assert contains(WINDOW, inner) is expected


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        pytest.param(hours(4, 6), False, id="touches the start"),
        pytest.param(hours(4, 7), True, id="runs into the start"),
        pytest.param(hours(9, 10), True, id="inside"),
        pytest.param(hours(17, 20), True, id="runs past the end"),
        pytest.param(hours(18, 20), False, id="touches the end"),
    ],
)
def test_overlap_needs_shared_time(other: Interval, expected: bool) -> None:
    assert overlap(WINDOW, other) is expected
    assert overlap(other, WINDOW) is expected

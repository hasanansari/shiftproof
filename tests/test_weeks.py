from datetime import UTC, date, datetime, timedelta

import pytest

from shiftproof.weeks import monday_of, window_of_weeks


@pytest.mark.parametrize(
    ("day", "monday"),
    [
        pytest.param(date(2026, 11, 2), date(2026, 11, 2), id="Monday"),
        pytest.param(date(2026, 11, 8), date(2026, 11, 2), id="Sunday"),
        pytest.param(date(2027, 1, 1), date(2026, 12, 28), id="across a new year"),
    ],
)
def test_monday_of(day: date, monday: date) -> None:
    assert monday_of(day) == monday


@pytest.mark.parametrize(
    ("monday", "weeks", "hours"),
    [
        pytest.param(date(2026, 11, 2), 1, 168, id="ordinary week"),
        pytest.param(date(2026, 3, 23), 1, 167, id="clocks go forward"),
        pytest.param(date(2026, 10, 19), 1, 169, id="clocks go back"),
        pytest.param(date(2026, 3, 23), 2, 335, id="two weeks"),
    ],
)
def test_window_lasts_real_hours(monday: date, weeks: int, hours: int) -> None:
    window = window_of_weeks(monday, "Europe/London", weeks)
    assert window.end - window.start == timedelta(hours=hours)


def test_window_starts_at_midnight_in_the_given_time_zone() -> None:
    window = window_of_weeks(date(2026, 11, 2), "Asia/Tokyo")
    assert window.start == datetime(2026, 11, 1, 15, tzinfo=UTC)
    assert window.end == datetime(2026, 11, 8, 15, tzinfo=UTC)

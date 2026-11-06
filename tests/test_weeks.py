from datetime import UTC, date, datetime, time, timedelta

import pytest

from shiftproof.model import Period
from shiftproof.weeks import monday_of, window_of_period, window_of_weeks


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


@pytest.mark.parametrize(
    ("start", "end", "hours"),
    [
        pytest.param(date(2026, 11, 4), date(2026, 11, 4), 24, id="one day"),
        pytest.param(date(2026, 11, 4), date(2026, 11, 6), 72, id="three days"),
        pytest.param(date(2026, 3, 29), date(2026, 3, 29), 23, id="clocks go forward"),
    ],
)
def test_period_includes_its_last_day(start: date, end: date, hours: int) -> None:
    window = window_of_period(Period(start=start, end=end), "Europe/London")
    assert window.start == datetime.combine(start, time(), tzinfo=UTC)
    assert window.end - window.start == timedelta(hours=hours)


def test_period_starts_at_local_midnight() -> None:
    summer_day = Period(start=date(2026, 7, 1), end=date(2026, 7, 1))
    window = window_of_period(summer_day, "Europe/London")
    assert window.start == datetime(2026, 6, 30, 23, tzinfo=UTC)
    assert window.end == datetime(2026, 7, 1, 23, tzinfo=UTC)

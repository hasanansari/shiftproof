"""Weeks and periods run from local midnight to local midnight, in real time."""

from datetime import date, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from shiftproof.intervals import Interval
from shiftproof.model import Period

MONDAY = 0
# Python's own names are in the language that the computer is set to.
_DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def name_of_day(day: date) -> str:
    return _DAYS[day.weekday()]


def first_day_of_week(day: date, weekday: int) -> date:
    """The last date up to this one that falls on the weekday, Monday being 0."""
    return day - timedelta(days=(day.weekday() - weekday) % 7)


def monday_of(day: date) -> date:
    return first_day_of_week(day, MONDAY)


def _midnight(day: date, timezone: str) -> datetime:
    return datetime.combine(day, time(), tzinfo=ZoneInfo(timezone))


# The rules ask for the same few weeks again for every employee and every rota.
@cache
def window_of_weeks(first_day: date, timezone: str, weeks: int = 1) -> Interval:
    end = first_day + timedelta(weeks=weeks)
    return Interval(start=_midnight(first_day, timezone), end=_midnight(end, timezone))


@cache
def window_of_period(period: Period, timezone: str) -> Interval:
    after = period.end + timedelta(days=1)
    return Interval(
        start=_midnight(period.start, timezone), end=_midnight(after, timezone)
    )

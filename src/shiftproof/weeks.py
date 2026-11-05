"""Weeks run from local midnight on one Monday to local midnight on the next."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from shiftproof.intervals import Interval


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _midnight(day: date, timezone: str) -> datetime:
    return datetime.combine(day, time(), tzinfo=ZoneInfo(timezone))


def window_of_weeks(monday: date, timezone: str, weeks: int = 1) -> Interval:
    end = monday + timedelta(weeks=weeks)
    return Interval(start=_midnight(monday, timezone), end=_midnight(end, timezone))

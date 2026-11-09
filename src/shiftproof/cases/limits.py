"""The Great Britain limits that the cases aim at.

They repeat what gb.yaml says and are not read from it, so the rules stay an outside
check of the cases (decision 84).
"""

from datetime import date, timedelta
from typing import NamedTuple

from shiftproof.model import Employee
from shiftproof.workers import age_on


class Limits(NamedTuple):
    daily_rest: timedelta
    weekly_rest: timedelta
    longest_work_without_break: timedelta
    break_minutes: int
    longest_day: timedelta | None


ADULT_AGE = 18
ADULT = Limits(
    daily_rest=timedelta(hours=11),
    weekly_rest=timedelta(hours=24),
    longest_work_without_break=timedelta(minutes=360),
    break_minutes=20,
    longest_day=None,
)
# Someone of 16 is left out, because their findings all need review (decision 38).
YOUNG_AGE = 17
YOUNG = Limits(
    daily_rest=timedelta(hours=12),
    weekly_rest=timedelta(hours=48),
    longest_work_without_break=timedelta(minutes=270),
    break_minutes=30,
    longest_day=timedelta(hours=8),
)


def limits_for(employee: Employee, on_date: date) -> Limits | None:
    age = age_on(employee.date_of_birth, on_date)
    if age >= ADULT_AGE:
        return ADULT
    return YOUNG if age == YOUNG_AGE else None

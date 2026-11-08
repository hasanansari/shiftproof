"""Builds rotas that every rule passes, by construction and without calling a rule."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from random import Random
from typing import NamedTuple, TypeVar
from zoneinfo import ZoneInfo

from shiftproof.cases.patterns import (
    ADULT_PATTERNS,
    MINIMUM_GAP,
    YOUNG_PATTERNS,
    ShiftPattern,
)
from shiftproof.cases.spec import RotaSpec
from shiftproof.model import Employee, Jurisdiction, Period, Rota, Shift

ItemT = TypeVar("ItemT")

DAYS_OFF_PER_WEEK = (2, 3)
YOUNG_AGES = (16, 17)
ADULT_BORN = date(1990, 1, 1)


class _Worker(NamedTuple):
    employee: Employee
    patterns: Sequence[ShiftPattern]


def _pick(options: Sequence[ItemT], random: Random) -> ItemT:
    # The other methods of Random have changed between Python versions.
    return options[int(random.random() * len(options))]


def _born_to_be(age: int, first_monday: date) -> date:
    # Counting each year as a leap year puts the birthday about two weeks before the
    # first Monday, so the age stays the same for the whole period.
    return first_monday - age * timedelta(days=366)


def _worker(number: int, spec: RotaSpec) -> _Worker:
    is_young = number < spec.young_workers
    age = YOUNG_AGES[number % len(YOUNG_AGES)]
    employee = Employee(
        id=f"e{number + 1:02}",
        date_of_birth=_born_to_be(age, spec.first_monday) if is_young else ADULT_BORN,
        jurisdiction=Jurisdiction.GB,
    )
    return _Worker(employee, YOUNG_PATTERNS if is_young else ADULT_PATTERNS)


def _working_days(monday: date, random: Random) -> list[date]:
    week = [monday + timedelta(days=n) for n in range(7)]
    days_off = _pick(DAYS_OFF_PER_WEEK, random)
    first_off = _pick(range(len(week) - days_off + 1), random)
    return week[:first_off] + week[first_off + days_off :]


def _shift(worker: _Worker, day: date, pattern: ShiftPattern, zone: ZoneInfo) -> Shift:
    # Adding hours to a time in a named zone would count them by the wall clock.
    start = datetime.combine(day, pattern.starts_at, zone).astimezone(UTC)
    return Shift(
        employee_id=worker.employee.id,
        start=start.astimezone(zone),
        end=(start + pattern.length()).astimezone(zone),
        unpaid_break_minutes=pattern.unpaid_break_minutes(),
    )


def _leaves_the_gap(earlier: Sequence[Shift], shift: Shift) -> bool:
    return not earlier or shift.start - earlier[-1].end >= MINIMUM_GAP


def _shifts_of(worker: _Worker, spec: RotaSpec, random: Random) -> list[Shift]:
    zone = ZoneInfo(spec.timezone)
    shifts: list[Shift] = []
    for week in range(spec.weeks):
        for day in _working_days(spec.first_monday + timedelta(weeks=week), random):
            possible = [_shift(worker, day, each, zone) for each in worker.patterns]
            rested = [shift for shift in possible if _leaves_the_gap(shifts, shift)]
            shifts.append(_pick(rested, random))
    return shifts


def _id_of(spec: RotaSpec) -> str:
    return (
        f"generated-seed{spec.seed}-employees{spec.employees}-weeks{spec.weeks}"
        f"-young{spec.young_workers}-{spec.first_monday}-{spec.timezone}"
    )


def generate_rota(spec: RotaSpec) -> Rota:
    random = Random(spec.seed)
    workers = [_worker(number, spec) for number in range(spec.employees)]
    last_sunday = spec.first_monday + timedelta(weeks=spec.weeks, days=-1)
    return Rota(
        id=_id_of(spec),
        timezone=spec.timezone,
        period=Period(start=spec.first_monday, end=last_sunday),
        employees=tuple(worker.employee for worker in workers),
        shifts=tuple(
            shift for worker in workers for shift in _shifts_of(worker, spec, random)
        ),
    )

"""Builds rotas that every rule passes, by construction and without calling a rule."""

from collections.abc import Sequence
from datetime import date, timedelta
from random import Random
from typing import NamedTuple
from zoneinfo import ZoneInfo

from shiftproof.cases.draws import pick
from shiftproof.cases.shifts import (
    ADULT_TERMS,
    YOUNG_TERMS,
    WorkTerms,
    draw_shift,
    opening_on,
)
from shiftproof.cases.spec import RotaSpec
from shiftproof.intervals import free_stretches
from shiftproof.model import Employee, Jurisdiction, Period, Rota, Shift

# An adult's weekly and daily rest may have to be added up, which makes 35 hours (A19).
REST_AROUND_DAYS_OFF = timedelta(hours=36)
YOUNG_AGES = (16, 17)
ADULT_BORN = date(1990, 1, 1)


class _Worker(NamedTuple):
    employee: Employee
    terms: WorkTerms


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
    return _Worker(employee, YOUNG_TERMS if is_young else ADULT_TERMS)


def _working_days(monday: date, terms: WorkTerms, random: Random) -> list[date]:
    week = [monday + timedelta(days=n) for n in range(7)]
    days_off = pick(terms.days_off, random)
    # The rest around a single day off has to lie inside the week. On a Monday or a
    # Sunday it could reach past the end of the rota, where nothing counts (A20).
    kept_free = 1 if days_off == 1 else 0
    first_off = pick(range(kept_free, len(week) - days_off - kept_free + 1), random)
    return week[:first_off] + week[first_off + days_off :]


def _rest_before(day: date, shifts: Sequence[Shift], terms: WorkTerms) -> timedelta:
    day_before = day - timedelta(days=1)
    worked_then = any(shift.end.date() == day_before for shift in shifts[-1:])
    return terms.limits.daily_rest if worked_then else REST_AROUND_DAYS_OFF


def _shifts_of(worker: _Worker, spec: RotaSpec, random: Random) -> list[Shift]:
    zone = ZoneInfo(spec.timezone)
    shifts: list[Shift] = []
    for week in range(spec.weeks):
        monday = spec.first_monday + timedelta(weeks=week)
        days = _working_days(monday, worker.terms, random)
        terms = worker.terms.spread_over(len(days))
        for day in days:
            free = free_stretches(shifts[-1:])[-1]
            opening = opening_on(day, zone, free, _rest_before(day, shifts, terms))
            shifts.append(draw_shift(worker.employee.id, terms, opening, random))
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

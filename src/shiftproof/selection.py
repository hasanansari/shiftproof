"""Picks the employees and shifts a rule reads out of a rota."""

from collections.abc import Mapping, Sequence
from datetime import date
from operator import attrgetter

from shiftproof.model import Employee, Rota, Shift
from shiftproof.weeks import monday_of


def employees_in(rota: Rota, jurisdiction: str) -> list[Employee]:
    return [
        employee for employee in rota.employees if employee.jurisdiction == jurisdiction
    ]


def shifts_by_start(rota: Rota, employee: Employee) -> list[Shift]:
    own = (shift for shift in rota.shifts if shift.employee_id == employee.id)
    return sorted(own, key=attrgetter("start"))


def shifts_by_business_date(rota: Rota, employee: Employee) -> dict[date, list[Shift]]:
    days: dict[date, list[Shift]] = {}
    for shift in shifts_by_start(rota, employee):
        days.setdefault(rota.business_date(shift), []).append(shift)
    return days


def grouped_by_week(days: Mapping[date, Sequence[Shift]]) -> dict[date, list[Shift]]:
    """Keyed by the Monday of the week in which each shift starts."""
    weeks: dict[date, list[Shift]] = {}
    for on_date, shifts in days.items():
        weeks.setdefault(monday_of(on_date), []).extend(shifts)
    return weeks


def shifts_by_week(rota: Rota, employee: Employee) -> dict[date, list[Shift]]:
    return grouped_by_week(shifts_by_business_date(rota, employee))

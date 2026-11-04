"""Picks the employees and shifts a rule reads out of a rota."""

from datetime import date
from operator import attrgetter

from shiftproof.model import Employee, Rota, Shift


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

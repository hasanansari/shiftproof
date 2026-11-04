"""Picks the employees and shifts a rule reads out of a rota."""

from operator import attrgetter

from shiftproof.model import Employee, Rota, Shift


def employees_in(rota: Rota, jurisdiction: str) -> list[Employee]:
    return [
        employee for employee in rota.employees if employee.jurisdiction == jurisdiction
    ]


def shifts_by_start(rota: Rota, employee: Employee) -> list[Shift]:
    own = (shift for shift in rota.shifts if shift.employee_id == employee.id)
    return sorted(own, key=attrgetter("start"))

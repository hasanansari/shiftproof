"""Picks the employees and shifts a rule reads out of a rota."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from itertools import chain
from operator import attrgetter, itemgetter

from shiftproof.intervals import Interval, overlap, working_interval
from shiftproof.model import Employee, Rota, Shift
from shiftproof.weeks import MONDAY, first_day_of_week


def employees_in(rota: Rota, jurisdiction: str) -> list[Employee]:
    return [
        employee for employee in rota.employees if employee.jurisdiction == jurisdiction
    ]


def part_of(rota: Rota, employee_id: str) -> Rota:
    own = tuple(shift for shift in rota.shifts if shift.employee_id == employee_id)
    themselves = tuple(each for each in rota.employees if each.id == employee_id)
    return rota.model_copy(update={"employees": themselves, "shifts": own})


def is_free(rota: Rota, employee_id: str, span: Interval) -> bool:
    return not any(
        overlap(working_interval(shift), span)
        for shift in rota.shifts
        if shift.employee_id == employee_id
    )


def shifts_by_start(rota: Rota, employee: Employee) -> list[Shift]:
    own = (shift for shift in rota.shifts if shift.employee_id == employee.id)
    return sorted(own, key=attrgetter("start"))


def shifts_by_business_date(rota: Rota, employee: Employee) -> dict[date, list[Shift]]:
    days: dict[date, list[Shift]] = {}
    for shift in shifts_by_start(rota, employee):
        days.setdefault(rota.business_date(shift), []).append(shift)
    return days


def grouped_by_week(
    days: Mapping[date, Sequence[Shift]], first_weekday: int = MONDAY
) -> dict[date, list[Shift]]:
    """Keyed by the first day of the week in which each shift starts."""
    weeks: dict[date, list[Shift]] = {}
    for on_date, shifts in days.items():
        weeks.setdefault(first_day_of_week(on_date, first_weekday), []).extend(shifts)
    return weeks


def weeks_with_work(
    days: Mapping[date, Sequence[Shift]], first_weekdays: Iterable[int]
) -> list[tuple[date, list[Shift]]]:
    """Every week that has a shift, for each weekday it can begin on, oldest first."""
    weeks = (grouped_by_week(days, first).items() for first in first_weekdays)
    return sorted(chain.from_iterable(weeks), key=itemgetter(0))


def shifts_by_week(rota: Rota, employee: Employee) -> dict[date, list[Shift]]:
    return grouped_by_week(shifts_by_business_date(rota, employee))

"""Ages and the worker classes that follow from them."""

from datetime import date
from enum import StrEnum

from shiftproof.config.schema import WorkerAgeBands
from shiftproof.model import Employee


class WorkerClass(StrEnum):
    CHILD = "CHILD"
    YOUNG = "YOUNG"
    ADULT = "ADULT"


def age_on(date_of_birth: date, on_date: date) -> int:
    # Comparing month and day puts a 29 February birthday on 1 March in other years.
    before_birthday = (on_date.month, on_date.day) < (
        date_of_birth.month,
        date_of_birth.day,
    )
    return on_date.year - date_of_birth.year - before_birthday


def worker_class(
    employee: Employee, on_date: date, age_bands: WorkerAgeBands
) -> WorkerClass:
    age = age_on(employee.date_of_birth, on_date)
    if age < age_bands.minimum_working_age:
        return WorkerClass.CHILD
    if age < age_bands.young_worker_under_age:
        return WorkerClass.YOUNG
    return WorkerClass.ADULT

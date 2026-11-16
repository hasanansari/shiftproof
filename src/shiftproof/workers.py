from datetime import date
from enum import StrEnum

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import CitedEntry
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
    employee: Employee, on_date: date, config: ResolvedConfig
) -> WorkerClass:
    age = age_on(employee.date_of_birth, on_date)
    if age < config.minimum_working_age.parameters.age:
        return WorkerClass.CHILD
    if age < config.young_worker_under_age.parameters.age:
        return WorkerClass.YOUNG
    return WorkerClass.ADULT


def young_worker_limits(
    employee: Employee, on_date: date, config: ResolvedConfig
) -> tuple[CitedEntry, ...]:
    upper, minimum = config.young_worker_under_age, config.minimum_working_age
    # At exactly the minimum age someone may still be below school-leaving age.
    if age_on(employee.date_of_birth, on_date) == minimum.parameters.age:
        return upper.cited_for_young(), minimum.cited_for_young()
    return (upper.cited_for_young(),)

from datetime import date
from typing import Annotated, Self

from pydantic import AfterValidator, Field, NonNegativeInt, model_validator

from shiftproof.model import FrozenModel, TimeZoneName

# Generated adults are born in 1990, so all of them are 18 from this date on.
EARLIEST_START = date(2009, 1, 1)


def _require_monday(day: date) -> date:
    if day.weekday() != 0:
        raise ValueError(f"must be a Monday, and {day} is not")
    return day


def _require_grown_adults(day: date) -> date:
    if day < EARLIEST_START:
        raise ValueError(
            f"must not be before {EARLIEST_START}, "
            "because generated adults are born in 1990"
        )
    return day


FirstMonday = Annotated[
    date, AfterValidator(_require_monday), AfterValidator(_require_grown_adults)
]


class RotaSpec(FrozenModel):
    # Python's generator ignores the sign, so -7 would repeat the rota of 7.
    seed: NonNegativeInt
    employees: int = Field(ge=1, le=50)
    weeks: int = Field(ge=1, le=12)
    first_monday: FirstMonday
    young_workers: NonNegativeInt = 0
    timezone: TimeZoneName = "Europe/London"

    @model_validator(mode="after")
    def _require_young_workers_among_employees(self) -> Self:
        if self.young_workers > self.employees:
            raise ValueError(
                f"{self.young_workers} young workers do not fit "
                f"among {self.employees} employees"
            )
        return self

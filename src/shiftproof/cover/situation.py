"""A rota with one open shift, because the person who had it called in sick."""

from datetime import timedelta
from typing import Self

from pydantic import model_validator

from shiftproof.intervals import Interval, overlap, working_interval
from shiftproof.model import FrozenModel, Rota, Shift

# The longest break that an answer can give, in minutes (decision 133).
LONGEST_BREAK = 60


def with_shift(rota: Rota, shift: Shift) -> Rota:
    return Rota(
        id=rota.id,
        timezone=rota.timezone,
        period=rota.period,
        employees=rota.employees,
        shifts=(*rota.shifts, shift),
    )


class Situation(FrozenModel):
    """All that an agent is shown. The rota no longer has the shift that is open."""

    sick_employee_id: str
    vacancy: Interval
    rota: Rota

    @model_validator(mode="after")
    def _require_sick_employee_in_rota(self) -> Self:
        if all(each.id != self.sick_employee_id for each in self.rota.employees):
            raise ValueError(f"the rota has no employee {self.sick_employee_id!r}")
        return self

    @model_validator(mode="after")
    def _require_room_for_every_break(self) -> Self:
        if self.minutes() <= LONGEST_BREAK:
            raise ValueError(f"vacancy must be longer than {LONGEST_BREAK} minutes")
        return self

    def minutes(self) -> int:
        return self.vacancy.length() // timedelta(minutes=1)

    def _is_free(self, employee_id: str) -> bool:
        return not any(
            overlap(working_interval(shift), self.vacancy)
            for shift in self.rota.shifts
            if shift.employee_id == employee_id
        )

    def colleagues(self) -> list[str]:
        ids = (employee.id for employee in self.rota.employees)
        return [each for each in ids if each != self.sick_employee_id]

    def free_colleagues(self) -> list[str]:
        return [each for each in self.colleagues() if self._is_free(each)]

    def replacement(self, employee_id: str, unpaid_break_minutes: int) -> Shift:
        return Shift(
            employee_id=employee_id,
            start=self.vacancy.start,
            end=self.vacancy.end,
            unpaid_break_minutes=unpaid_break_minutes,
        )

    def covered_by(self, employee_id: str, unpaid_break_minutes: int) -> Rota:
        return with_shift(
            self.rota, self.replacement(employee_id, unpaid_break_minutes)
        )

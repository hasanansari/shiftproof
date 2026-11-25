"""A week that nobody works yet: the employees, and the slots that need one of them."""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Annotated, Self
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.intervals import Interval
from shiftproof.model import (
    Employee,
    FrozenModel,
    Instant,
    Period,
    Rota,
    Shift,
    TimeZoneName,
    repeated,
)


class Slot(FrozenModel):
    id: str
    start: Instant
    end: Instant

    @model_validator(mode="after")
    def _require_room_for_every_break(self) -> Self:
        if self.end - self.start <= timedelta(minutes=LONGEST_BREAK):
            raise ValueError(f"slot must be longer than {LONGEST_BREAK} minutes")
        return self

    def interval(self) -> Interval:
        return Interval(start=self.start, end=self.end)

    def worked_by(self, employee_id: str, unpaid_break_minutes: int) -> Shift:
        return Shift(
            employee_id=employee_id,
            start=self.start,
            end=self.end,
            unpaid_break_minutes=unpaid_break_minutes,
        )


class Assignment(FrozenModel):
    """Who works a slot, and with what break."""

    slot: str
    employee_id: str
    # Strict, or a break of "30" or true would count as a number.
    unpaid_break_minutes: int = Field(strict=True, ge=0, le=LONGEST_BREAK)


class Brief(FrozenModel):
    """All that an agent is shown."""

    id: str
    timezone: TimeZoneName
    period: Period
    employees: Annotated[tuple[Employee, ...], Field(min_length=1)]
    slots: Annotated[tuple[Slot, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def _reject_repeated_ids(self) -> Self:
        for group in (self.employees, self.slots):
            if ids := repeated(each.id for each in group):
                raise ValueError(f"duplicate ids: {ids}")
        return self

    @model_validator(mode="after")
    def _require_slots_to_start_in_period(self) -> Self:
        for slot in self.slots:
            if not self.period.includes(self._date_of(slot)):
                raise ValueError(f"slot {slot.id!r} starts outside the period")
        return self

    def _date_of(self, slot: Slot) -> date:
        return slot.start.astimezone(ZoneInfo(self.timezone)).date()

    def first_date(self) -> date:
        """The one that decides which parameters apply once every slot is filled."""
        return min(map(self._date_of, self.slots))

    def filled_by(self, assignments: Iterable[Assignment]) -> Rota:
        """The rota that valid assignments make. It has no slot that they leave out."""
        slots = {slot.id: slot for slot in self.slots}
        return Rota(
            id=self.id,
            timezone=self.timezone,
            period=self.period,
            employees=self.employees,
            shifts=tuple(
                slots[each.slot].worked_by(each.employee_id, each.unpaid_break_minutes)
                for each in assignments
            ),
        )

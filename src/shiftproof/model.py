"""Models are immutable so that no check can change the data it is judging."""

from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum
from functools import cache
from itertools import pairwise
from operator import attrgetter
from typing import Annotated, Self
from zoneinfo import ZoneInfo, available_timezones

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


def _pin_utc_offset(moment: datetime) -> datetime:
    # Python compares and subtracts datetimes that share a zone by wall clock,
    # which miscounts hours across a clock change. Fixed offsets avoid that.
    if isinstance(moment.tzinfo, timezone):
        return moment
    return datetime.fromisoformat(moment.isoformat())


Instant = Annotated[AwareDatetime, AfterValidator(_pin_utc_offset)]

_iana_timezone_names = cache(available_timezones)


def _require_iana_name(name: str) -> str:
    # ZoneInfo alone accepts wrong-case names on case-insensitive filesystems.
    if name not in _iana_timezone_names():
        raise ValueError(f"unknown IANA timezone: {name!r}")
    return name


TimeZoneName = Annotated[str, AfterValidator(_require_iana_name)]


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Jurisdiction(StrEnum):
    GB = "GB"
    IE = "IE"
    NI = "NI"


class Employee(FrozenModel):
    id: str
    date_of_birth: date
    jurisdiction: Jurisdiction
    opted_out_of_48h_limit: bool = False
    # The employer has chosen weekly rest per fortnight, which only adults can have.
    fortnightly_rest: bool = False


class Shift(FrozenModel):
    employee_id: str
    start: Instant
    end: Instant
    unpaid_break_minutes: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _require_end_after_start(self) -> Self:
        if self.end <= self.start:
            raise ValueError("shift end must be after shift start")
        return self

    @model_validator(mode="after")
    def _require_break_shorter_than_shift(self) -> Self:
        # Compared as minutes because a huge proposed break would overflow timedelta.
        shift_minutes = (self.end - self.start) / timedelta(minutes=1)
        if self.unpaid_break_minutes >= shift_minutes:
            raise ValueError("unpaid break must be shorter than the shift")
        return self


class Period(FrozenModel):
    """Both dates are included, and are local dates in the time zone of the rota."""

    start: date
    end: date

    @model_validator(mode="after")
    def _require_end_not_before_start(self) -> Self:
        if self.end < self.start:
            raise ValueError("end must not be before start")
        return self

    def includes(self, day: date) -> bool:
        return self.start <= day <= self.end


def repeated(values: Iterable[str]) -> list[str]:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def _reject_duplicate_ids(employees: Iterable[Employee]) -> None:
    duplicates = repeated(employee.id for employee in employees)
    if duplicates:
        raise ValueError(f"duplicate employee ids: {duplicates}")


def _reject_unknown_employees(
    shifts: Iterable[Shift], employees: Iterable[Employee]
) -> None:
    known = {employee.id for employee in employees}
    unknown = sorted({shift.employee_id for shift in shifts} - known)
    if unknown:
        raise ValueError(f"shifts name unknown employees: {unknown}")


def _reject_overlapping_shifts(shifts: Iterable[Shift]) -> None:
    ordered = sorted(shifts, key=attrgetter("employee_id", "start"))
    for earlier, later in pairwise(ordered):
        if earlier.employee_id == later.employee_id and later.start < earlier.end:
            raise ValueError(
                f"overlapping shifts for employee {later.employee_id!r}: "
                f"one starts at {later.start.isoformat()} "
                f"before another ends at {earlier.end.isoformat()}"
            )


class Rota(FrozenModel):
    id: str
    timezone: TimeZoneName = "Europe/London"
    period: Period | None = None
    employees: tuple[Employee, ...]
    shifts: tuple[Shift, ...]

    @model_validator(mode="after")
    def _check_employees_and_shifts(self) -> Self:
        _reject_duplicate_ids(self.employees)
        _reject_unknown_employees(self.shifts, self.employees)
        _reject_overlapping_shifts(self.shifts)
        return self

    @model_validator(mode="after")
    def _require_shifts_to_start_in_period(self) -> Self:
        if self.period is not None:
            self._reject_shifts_outside(self.period)
        return self

    def _reject_shifts_outside(self, period: Period) -> None:
        for shift in self.shifts:
            if not period.includes(self.business_date(shift)):
                raise ValueError(
                    f"shift of employee {shift.employee_id!r} "
                    f"starting {shift.start.isoformat()} "
                    f"is outside the period {period.start} to {period.end}"
                )

    def business_date(self, shift: Shift) -> date:
        """A shift that runs past midnight belongs entirely to the day it began."""
        return shift.start.astimezone(ZoneInfo(self.timezone)).date()


class Severity(StrEnum):
    VIOLATION = "VIOLATION"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class Finding(FrozenModel):
    rule_id: str
    severity: Severity
    employee_id: str
    business_date: date
    span_start: Instant
    span_end: Instant
    message: str
    citation: str

    def sort_key(self) -> tuple[date, str, str, datetime, datetime, str]:
        """The serialised form breaks any remaining tie, so sorted findings come out
        identical whatever order the rules produced them in.
        """
        return (
            self.business_date,
            self.employee_id,
            self.rule_id,
            self.span_start,
            self.span_end,
            self.model_dump_json(),
        )

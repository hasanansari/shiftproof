from datetime import date
from enum import StrEnum
from typing import Generic, Self, TypeVar

from pydantic import (
    Field,
    HttpUrl,
    PositiveInt,
    field_validator,
    model_validator,
)

from shiftproof.model import FrozenModel


class ParameterStatus(StrEnum):
    IN_FORCE = "IN_FORCE"
    PLANNED = "PLANNED"
    UNVERIFIED = "UNVERIFIED"


class Source(FrozenModel):
    citation: str = Field(min_length=1)
    url: HttpUrl
    accessed: date | None = None


class DailyRestParams(FrozenModel):
    adult_min_hours: PositiveInt
    young_min_hours: PositiveInt


class BreakTier(FrozenModel):
    working_time_over_minutes: PositiveInt
    break_minutes: PositiveInt


class BreakParams(FrozenModel):
    # Every threshold that is exceeded applies. Irish law, for one, sets two.
    adult: tuple[BreakTier, ...] = Field(min_length=1)
    young: tuple[BreakTier, ...] = Field(min_length=1)


class RestOption(FrozenModel):
    rest_periods: PositiveInt
    rest_hours: PositiveInt
    # Weekly rest is judged in whole weeks, so no other period could be applied.
    period_days: PositiveInt = Field(multiple_of=7)


class WeeklyRestParams(FrozenModel):
    # Options are alternatives: meeting any one of them is enough.
    adult: tuple[RestOption, ...] = Field(min_length=1)
    young: tuple[RestOption, ...] = Field(min_length=1)


class YoungWorkerHoursParams(FrozenModel):
    max_hours_per_day: PositiveInt
    max_hours_per_week: PositiveInt


class AgeLimit(FrozenModel):
    age: PositiveInt


ParamsT = TypeVar("ParamsT")


class VersionedEntry(FrozenModel, Generic[ParamsT]):
    effective_from: date
    status: ParameterStatus
    source: Source
    parameters: ParamsT

    @model_validator(mode="after")
    def _require_access_date_unless_unverified(self) -> Self:
        unverified = self.status is ParameterStatus.UNVERIFIED
        if unverified != (self.source.accessed is None):
            raise ValueError("accessed must be unset if UNVERIFIED and set otherwise")
        return self


class JurisdictionConfig(FrozenModel):
    jurisdiction: str = Field(pattern="^[A-Z]{2}$")
    young_worker_under_age: tuple[VersionedEntry[AgeLimit], ...] = Field(min_length=1)
    minimum_working_age: tuple[VersionedEntry[AgeLimit], ...] = Field(min_length=1)
    daily_rest: tuple[VersionedEntry[DailyRestParams], ...] = Field(min_length=1)
    breaks: tuple[VersionedEntry[BreakParams], ...] = Field(min_length=1)
    weekly_rest: tuple[VersionedEntry[WeeklyRestParams], ...] = Field(min_length=1)
    young_worker_hours: tuple[VersionedEntry[YoungWorkerHoursParams], ...] = Field(
        min_length=1
    )

    @field_validator(
        "young_worker_under_age",
        "minimum_working_age",
        "daily_rest",
        "breaks",
        "weekly_rest",
        "young_worker_hours",
    )
    @classmethod
    def _require_oldest_first(
        cls, entries: tuple[VersionedEntry[object], ...]
    ) -> tuple[VersionedEntry[object], ...]:
        starts = [entry.effective_from for entry in entries]
        if starts != sorted(set(starts)):
            raise ValueError("entries must run oldest first, one per effective_from")
        return entries

"""What a key says about one case. It holds what the checker found, for every answer."""

from collections.abc import Sequence
from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AfterValidator, Field, TypeAdapter, model_validator

from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import FrozenModel, Severity
from shiftproof.scoring.key import reject_repeated_ids


class Bucket(StrEnum):
    """How many employees can lawfully cover."""

    NONE = "none"
    ONE = "one"
    FEW = "few"
    MANY = "many"


_BUCKETS = {0: Bucket.NONE, 1: Bucket.ONE, 2: Bucket.FEW, 3: Bucket.FEW}


def bucket_of(feasible_employees: int) -> Bucket:
    return _BUCKETS.get(feasible_employees, Bucket.MANY)


class Consequence(FrozenModel):
    """A finding about the employee who takes the shift."""

    rule_id: str
    severity: Severity
    business_date: date


class Outcome(FrozenModel):
    """What is found with any break from the shortest to the longest, in minutes."""

    shortest_break: int
    longest_break: int
    findings: tuple[Consequence, ...]

    def breaks(self) -> range:
        return range(self.shortest_break, self.longest_break + 1)


class Candidate(FrozenModel):
    """The outcome with the fewest findings comes first, then the shorter break."""

    employee_id: str
    outcomes: tuple[Outcome, ...]


class CoverKeyEntry(FrozenModel):
    """Every employee but the sick one is in exactly one of the three lists."""

    id: str
    bucket: Bucket
    sick_employee_id: str
    feasible: tuple[Candidate, ...]
    blocked: tuple[Candidate, ...]
    overlap: tuple[str, ...]

    @model_validator(mode="after")
    def _require_the_bucket_of_its_feasible_employees(self) -> Self:
        count = len(self.feasible)
        if self.bucket is not bucket_of(count):
            raise ValueError(f"bucket {self.bucket} does not fit {count} feasible")
        return self

    def candidates(self) -> tuple[Candidate, ...]:
        """Everyone whose own shifts leave room for the vacancy."""
        return *self.feasible, *self.blocked


def _require_every_break(entries: Sequence[CoverKeyEntry]) -> Sequence[CoverKeyEntry]:
    for entry in entries:
        for candidate in entry.candidates():
            breaks = [each for part in candidate.outcomes for each in part.breaks()]
            if sorted(breaks) != list(range(LONGEST_BREAK + 1)):
                raise ValueError(
                    f"{entry.id} does not have one outcome for each break "
                    f"of {candidate.employee_id}"
                )
    return entries


_KEY = TypeAdapter(
    Annotated[
        tuple[CoverKeyEntry, ...],
        Field(min_length=1),
        AfterValidator(reject_repeated_ids),
        AfterValidator(_require_every_break),
    ]
)


def read_cover_key(document: bytes) -> tuple[CoverKeyEntry, ...]:
    return _KEY.validate_json(document)

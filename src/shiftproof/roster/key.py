"""What a key says about one week. One lawful answer is known, and there are others."""

from enum import StrEnum
from typing import Annotated, NamedTuple, Self

from pydantic import AfterValidator, Field, TypeAdapter, model_validator

from shiftproof.model import FrozenModel
from shiftproof.roster.brief import Assignment, Brief
from shiftproof.scoring.key import reject_repeated_ids


class Band(StrEnum):
    """How full the week is."""

    LOOSE = "loose"
    NORMAL = "normal"
    TIGHT = "tight"


# Slots for each employee. The generator gives an adult 4 to 6 shifts a week and someone
# of 17 has 4 or 5, so a week is tight only if most adults work five or six days.
NORMAL_FROM = 4.75
TIGHT_FROM = 5.25


def band_of(slots: int, employees: int) -> Band:
    for_each = slots / employees
    if for_each < NORMAL_FROM:
        return Band.LOOSE
    return Band.NORMAL if for_each < TIGHT_FROM else Band.TIGHT


class RosterKeyEntry(FrozenModel):
    id: str
    band: Band
    employees: int
    slots: int
    # Who had each shift before it became a slot.
    reference: tuple[Assignment, ...]

    @model_validator(mode="after")
    def _require_the_band_of_its_size(self) -> Self:
        if self.band is not band_of(self.slots, self.employees):
            raise ValueError(
                f"band {self.band} does not fit {self.slots} slots "
                f"for {self.employees} employees"
            )
        return self


class RosterCase(NamedTuple):
    brief: Brief
    key: RosterKeyEntry

    @property
    def id(self) -> str:
        return self.key.id


_KEY = TypeAdapter(
    Annotated[
        tuple[RosterKeyEntry, ...],
        Field(min_length=1),
        AfterValidator(reject_repeated_ids),
    ]
)


def read_roster_key(document: bytes) -> tuple[RosterKeyEntry, ...]:
    return _KEY.validate_json(document)

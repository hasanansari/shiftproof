from collections.abc import Sequence
from typing import Annotated, TypeVar

from pydantic import AfterValidator, Field, TypeAdapter

from shiftproof.cases.key import KeyEntry
from shiftproof.model import Severity, repeated
from shiftproof.scoring.matching import HasId

EntryT = TypeVar("EntryT", bound=HasId)


def reject_repeated_ids(entries: Sequence[EntryT]) -> Sequence[EntryT]:
    duplicates = repeated(entry.id for entry in entries)
    if duplicates:
        raise ValueError(f"duplicate case ids: {duplicates}")
    return entries


def _reject_reviews(entries: Sequence[KeyEntry]) -> Sequence[KeyEntry]:
    # A claim has no severity, so it would be scored as if it claimed a violation.
    for entry in entries:
        if any(each.severity is not Severity.VIOLATION for each in entry.answer):
            raise ValueError(f"{entry.id} has an answer that is not a VIOLATION")
    return entries


_KEY = TypeAdapter(
    Annotated[
        tuple[KeyEntry, ...],
        Field(min_length=1),
        AfterValidator(reject_repeated_ids),
        AfterValidator(_reject_reviews),
    ]
)


def read_key(document: bytes) -> tuple[KeyEntry, ...]:
    return _KEY.validate_json(document)

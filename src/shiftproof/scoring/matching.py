"""Lines up the runs of an answers file with a key, whatever the suite asks."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from operator import attrgetter
from typing import Protocol, TypeVar

from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import Meta, NoAnswer

NOT_IN_THE_RUN = NoAnswer(reason="the run has no entry for this case")


class HasId(Protocol):
    @property
    def id(self) -> str: ...


class HasKey(Protocol):
    @property
    def key(self) -> HasId: ...


EntryT = TypeVar("EntryT", bound=HasId)


class UnknownCase(FrozenModel):
    run: int
    id: str


def first_by_id(entries: Iterable[EntryT], limit: int | None) -> list[EntryT]:
    """The cases that a run with this limit asks about."""
    return sorted(entries, key=attrgetter("id"))[:limit]


def asked_about(key: Sequence[EntryT], meta: Meta | None) -> Sequence[EntryT]:
    if meta is None:
        return key
    first = {entry.id for entry in first_by_id(key, meta.cases)}
    return [entry for entry in key if entry.id in first]


def not_in_the_key(
    key: Sequence[HasId], runs: Sequence[Mapping[str, object]]
) -> tuple[UnknownCase, ...]:
    known = {entry.id for entry in key}
    return tuple(
        UnknownCase(run=number, id=case_id)
        for number, run in enumerate(runs, start=1)
        for case_id in run
        if case_id not in known
    )


def passes_per_case(key: Sequence[HasId], passed: Iterable[HasKey]) -> list[int]:
    passes = Counter(score.key.id for score in passed)
    return [passes[entry.id] for entry in key]

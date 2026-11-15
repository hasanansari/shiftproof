"""What each of two answers files brings to a comparison, whatever the suite asks."""

from collections.abc import Callable, Sequence
from itertools import chain
from typing import NamedTuple, Protocol, TypeVar

from shiftproof.scoring.answers import Meta
from shiftproof.scoring.matching import HasId, asked_about, passes_per_case
from shiftproof.scoring.paired import PassCounts
from shiftproof.scoring.summary import Rate, ScoredT, rate_of


class HasMeta(Protocol):
    @property
    def meta(self) -> Meta | None: ...


EntryT = TypeVar("EntryT", bound=HasId)
AnswersT = TypeVar("AnswersT", bound=HasMeta)


class Side(NamedTuple):
    """The rate and the counts are for the cases that both files were asked about."""

    meta: Meta | None
    cases_not_asked: int
    rate: Rate
    passed: PassCounts


def _side_of(
    key: Sequence[HasId],
    meta: Meta | None,
    by_run: Sequence[Sequence[ScoredT]],
    passes: Callable[[ScoredT], bool],
) -> Side:
    scores = list(chain.from_iterable(by_run))
    passed = [score for score in scores if passes(score)]
    cases = [score.key for score in by_run[0]]
    return Side(
        meta=meta,
        cases_not_asked=len(key) - len(asked_about(key, meta)),
        rate=rate_of(scores, passes),
        passed=PassCounts(passes_per_case(cases, passed), runs=len(by_run)),
    )


def sides_of(
    key: Sequence[EntryT],
    a: AnswersT,
    b: AnswersT,
    score: Callable[[Sequence[EntryT], AnswersT], Sequence[Sequence[ScoredT]]],
    passes: Callable[[ScoredT], bool],
) -> tuple[Side, Side]:
    asked_in_both = asked_about(asked_about(key, a.meta), b.meta)
    return (
        _side_of(key, a.meta, score(asked_in_both, a), passes),
        _side_of(key, b.meta, score(asked_in_both, b), passes),
    )

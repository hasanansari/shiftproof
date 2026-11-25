"""Compares the first attempts at the cases with the final ones."""

from collections.abc import Sequence
from statistics import fmean
from typing import Protocol, TypeVar

from shiftproof.model import FrozenModel
from shiftproof.scoring.matching import HasKey
from shiftproof.scoring.summary import Rate, rate_of


class Attempted(HasKey, Protocol):
    @property
    def attempts(self) -> tuple[str, ...]: ...

    def passes(self) -> bool: ...


AttemptedT = TypeVar("AttemptedT", bound=Attempted)


class Repairs(FrozenModel):
    passed_first: Rate
    # Failed on the first attempt and passed on the last one, counted in every run.
    repaired: int
    mean_attempts: float


def repairs_in(final: Sequence[AttemptedT], first: Sequence[AttemptedT]) -> Repairs:
    """Takes the scores of both answers to each case, in one order."""
    pairs = zip(first, final, strict=True)
    return Repairs(
        passed_first=rate_of(first, lambda score: score.passes()),
        repaired=sum(last.passes() and not one.passes() for one, last in pairs),
        mean_attempts=fmean(len(score.attempts) for score in final),
    )

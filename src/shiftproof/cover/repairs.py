"""Compares the first attempts at the cases with the final ones."""

from collections.abc import Sequence
from statistics import fmean

from shiftproof.cover.answers import CoverAnswer, read_decision
from shiftproof.cover.score import CoverScore, score_cover
from shiftproof.model import FrozenModel
from shiftproof.scoring.matching import NOT_IN_THE_RUN
from shiftproof.scoring.summary import Rate, rate_of


class Repairs(FrozenModel):
    passed_first: Rate
    # Failed on the first attempt and passed on the last one, counted in every run.
    repaired: int
    mean_attempts: float


def _first_answer(score: CoverScore) -> CoverAnswer:
    return read_decision(score.attempts[0]) if score.attempts else NOT_IN_THE_RUN


def _passes_first(score: CoverScore) -> bool:
    return score_cover(score.run, score.key, _first_answer(score)).passes()


def repairs_in(scores: Sequence[CoverScore]) -> Repairs:
    return Repairs(
        passed_first=rate_of(scores, _passes_first),
        repaired=sum(each.passes() and not _passes_first(each) for each in scores),
        mean_attempts=fmean(len(each.attempts) for each in scores),
    )

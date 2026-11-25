"""Adds up scored rosters, for each run and for all runs together."""

from collections import Counter
from collections.abc import Sequence
from statistics import fmean

from shiftproof.model import FrozenModel
from shiftproof.roster.answers import RosterAnswer, RosterRun
from shiftproof.roster.judge import RosterFailure
from shiftproof.roster.key import Band, RosterCase
from shiftproof.roster.score import RosterScore, score_roster
from shiftproof.scoring.answers import Meta, Predictions
from shiftproof.scoring.matching import (
    NOT_IN_THE_RUN,
    UnknownCase,
    asked_about,
    not_in_the_key,
    passes_per_case,
)
from shiftproof.scoring.stats import pass_hat_k
from shiftproof.scoring.summary import Rate, rate_of
from shiftproof.scoring.usage import Usage, usage_of


class Tally(FrozenModel):
    cases: int
    passed: Rate
    # Of all cases. An answer that makes no rota is not lawful.
    lawful: Rate
    # A mean over cases of different sizes, so it has no interval of a rate.
    coverage: float
    failures: dict[RosterFailure, int]


class RosterScores(FrozenModel):
    total: Tally
    by_band: dict[Band, Tally]


class RosterReport(FrozenModel):
    meta: Meta | None
    cases_not_asked: int
    usage: Usage | None
    runs: tuple[RosterScores, ...]
    all_runs: RosterScores
    pass_hat_k: tuple[float, ...]
    failed_cases: tuple[RosterScore, ...]
    not_in_the_key: tuple[UnknownCase, ...]


def _tally(scores: Sequence[RosterScore]) -> Tally:
    failures = Counter(score.failure for score in scores)
    return Tally(
        cases=len({score.key.id for score in scores}),
        passed=rate_of(scores, RosterScore.passes),
        lawful=rate_of(scores, lambda score: score.lawful),
        coverage=fmean(map(RosterScore.coverage, scores)),
        failures={kind: failures[kind] for kind in RosterFailure},
    )


def _summarise(scores: Sequence[RosterScore]) -> RosterScores:
    in_bands = {
        band: [score for score in scores if score.key.band is band] for band in Band
    }
    return RosterScores(
        total=_tally(scores),
        by_band={band: _tally(group) for band, group in in_bands.items() if group},
    )


def _score_run(
    number: int, cases: Sequence[RosterCase], run: RosterRun
) -> list[RosterScore]:
    return [
        score_roster(number, case, run.get(case.id, NOT_IN_THE_RUN)) for case in cases
    ]


def score_rosters(
    cases: Sequence[RosterCase], predictions: Predictions[RosterAnswer]
) -> RosterReport:
    asked, runs = asked_about(cases, predictions.meta), predictions.runs
    by_run = [_score_run(number, asked, run) for number, run in enumerate(runs, 1)]
    scores = [score for run in by_run for score in run]
    passed = [score for score in scores if score.passes()]
    tokens = predictions.tokens
    return RosterReport(
        meta=predictions.meta,
        cases_not_asked=len(cases) - len(asked),
        usage=usage_of(tokens, len(passed), None) if tokens else None,
        runs=tuple(map(_summarise, by_run)),
        all_runs=_summarise(scores),
        pass_hat_k=pass_hat_k(passes_per_case(asked, passed), len(runs)),
        failed_cases=tuple(score for score in scores if not score.passes()),
        not_in_the_key=not_in_the_key(cases, runs),
    )

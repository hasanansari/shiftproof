"""Adds up scored rosters, for each run and for all runs together."""

from collections import Counter
from collections.abc import Sequence
from itertools import chain
from statistics import fmean

from shiftproof.model import FrozenModel
from shiftproof.roster.answers import RosterPredictions, RosterRun, read_roster
from shiftproof.roster.judge import RosterFailure
from shiftproof.roster.key import Band, RosterCase
from shiftproof.roster.score import RosterScore, score_roster
from shiftproof.scoring.attempts import AttemptsInRun, MetaWithAttempts, at_first
from shiftproof.scoring.matching import (
    NOT_IN_THE_RUN,
    UnknownCase,
    asked_about,
    not_in_the_key,
    passes_per_case,
)
from shiftproof.scoring.repairs import Repairs, repairs_in
from shiftproof.scoring.stats import pass_hat_k
from shiftproof.scoring.summary import Rate, rate_of
from shiftproof.scoring.usage import Prices, Usage, usage_of


class Tally(FrozenModel):
    cases: int
    passed: Rate
    # Of all cases. An answer that makes no rota is not lawful.
    lawful: Rate
    # A mean over cases of different sizes, so it has no interval of a rate.
    coverage: float
    failures: dict[RosterFailure, int]


class RosterScores(FrozenModel):
    """All of these are about the final answers."""

    total: Tally
    by_band: dict[Band, Tally]


class RosterReport(FrozenModel):
    meta: MetaWithAttempts | None
    cases_not_asked: int
    usage: Usage | None
    runs: tuple[RosterScores, ...]
    all_runs: RosterScores
    # These two are missing if the answers file has no attempts.
    first_attempt: Tally | None
    repairs: Repairs | None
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
    number: int, cases: Sequence[RosterCase], run: RosterRun, attempts: AttemptsInRun
) -> list[RosterScore]:
    return [
        score_roster(
            number,
            case,
            run.get(case.id, NOT_IN_THE_RUN),
            attempts.get(case.id, ()),
        )
        for case in cases
    ]


def scored_rosters(
    cases: Sequence[RosterCase], predictions: RosterPredictions
) -> list[list[RosterScore]]:
    attempts = predictions.attempts or [{} for _ in predictions.runs]
    by_run = zip(predictions.runs, attempts, strict=True)
    return [
        _score_run(number, cases, run, tried)
        for number, (run, tried) in enumerate(by_run, start=1)
    ]


def _first_scores(
    cases: Sequence[RosterCase], predictions: RosterPredictions
) -> list[RosterScore]:
    first = at_first(predictions, read_roster)
    return [*chain.from_iterable(scored_rosters(cases, first))] if first else []


def score_rosters(
    cases: Sequence[RosterCase],
    predictions: RosterPredictions,
    prices: Prices | None = None,
) -> RosterReport:
    asked, runs = asked_about(cases, predictions.meta), predictions.runs
    by_run = scored_rosters(asked, predictions)
    scores = [*chain.from_iterable(by_run)]
    first = _first_scores(asked, predictions)
    passed = [score for score in scores if score.passes()]
    tokens = predictions.tokens
    return RosterReport(
        meta=predictions.meta,
        cases_not_asked=len(cases) - len(asked),
        usage=usage_of(tokens, len(passed), prices) if tokens else None,
        runs=tuple(map(_summarise, by_run)),
        all_runs=_summarise(scores),
        first_attempt=_tally(first) if first else None,
        repairs=repairs_in(scores, first) if first else None,
        pass_hat_k=pass_hat_k(passes_per_case(asked, passed), len(runs)),
        failed_cases=tuple(score for score in scores if not score.passes()),
        not_in_the_key=not_in_the_key(cases, runs),
    )

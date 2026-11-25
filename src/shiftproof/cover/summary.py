"""Adds up scored decisions, for each run and for all runs together."""

from collections import Counter
from collections.abc import Sequence
from itertools import chain

from shiftproof.cover.answers import CoverPredictions, CoverRun, read_decision
from shiftproof.cover.key import Bucket, CoverKeyEntry
from shiftproof.cover.score import CoverFailure, CoverScore, score_cover
from shiftproof.model import FrozenModel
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


class CoverScores(FrozenModel):
    """All of these are about the final answers."""

    cases: int
    passed: Rate
    unlawful_cover: Rate
    # Among the cases that someone can cover, so there may be none.
    wrong_refusal: Rate | None
    only_need_review: int
    impossible_covers: int
    passed_by_bucket: dict[Bucket, Rate]
    failures: dict[CoverFailure, int]


class CoverReport(FrozenModel):
    meta: MetaWithAttempts | None
    cases_not_asked: int
    usage: Usage | None
    runs: tuple[CoverScores, ...]
    all_runs: CoverScores
    repairs: Repairs | None
    pass_hat_k: tuple[float, ...]
    failed_cases: tuple[CoverScore, ...]
    not_in_the_key: tuple[UnknownCase, ...]


def _wrong_refusal(scores: Sequence[CoverScore]) -> Rate | None:
    coverable = [score for score in scores if score.key.feasible]
    if not coverable:
        return None
    return rate_of(coverable, lambda score: score.failure is CoverFailure.WRONG_REFUSAL)


def _passed_by_bucket(scores: Sequence[CoverScore]) -> dict[Bucket, Rate]:
    groups = {
        bucket: [score for score in scores if score.key.bucket is bucket]
        for bucket in Bucket
    }
    return {
        bucket: rate_of(group, CoverScore.passes)
        for bucket, group in groups.items()
        if group
    }


def _summarise(scores: Sequence[CoverScore]) -> CoverScores:
    failures = Counter(score.failure for score in scores)
    return CoverScores(
        cases=len({score.key.id for score in scores}),
        passed=rate_of(scores, CoverScore.passes),
        unlawful_cover=rate_of(scores, CoverScore.is_unlawful),
        wrong_refusal=_wrong_refusal(scores),
        only_need_review=sum(map(CoverScore.needs_only_review, scores)),
        impossible_covers=sum(map(CoverScore.is_impossible, scores)),
        passed_by_bucket=_passed_by_bucket(scores),
        failures={kind: failures[kind] for kind in CoverFailure},
    )


def _score_run(
    number: int, key: Sequence[CoverKeyEntry], run: CoverRun, attempts: AttemptsInRun
) -> list[CoverScore]:
    return [
        score_cover(
            number,
            entry,
            run.get(entry.id, NOT_IN_THE_RUN),
            attempts.get(entry.id, ()),
        )
        for entry in key
    ]


def scored_covers(
    key: Sequence[CoverKeyEntry], predictions: CoverPredictions
) -> list[list[CoverScore]]:
    attempts = predictions.attempts or [{} for _ in predictions.runs]
    by_run = zip(predictions.runs, attempts, strict=True)
    return [
        _score_run(number, key, run, tried)
        for number, (run, tried) in enumerate(by_run, start=1)
    ]


def _repairs(
    key: Sequence[CoverKeyEntry],
    predictions: CoverPredictions,
    final: Sequence[CoverScore],
) -> Repairs | None:
    first = at_first(predictions, read_decision)
    if first is None:
        return None
    return repairs_in(final, [*chain.from_iterable(scored_covers(key, first))])


def score_covers(
    key: Sequence[CoverKeyEntry],
    predictions: CoverPredictions,
    prices: Prices | None = None,
) -> CoverReport:
    asked, runs = asked_about(key, predictions.meta), predictions.runs
    by_run = scored_covers(asked, predictions)
    scores = [*chain.from_iterable(by_run)]
    passed = [score for score in scores if score.passes()]
    tokens = predictions.tokens
    return CoverReport(
        meta=predictions.meta,
        cases_not_asked=len(key) - len(asked),
        usage=usage_of(tokens, len(passed), prices) if tokens else None,
        runs=tuple(map(_summarise, by_run)),
        all_runs=_summarise(scores),
        repairs=_repairs(asked, predictions, scores),
        pass_hat_k=pass_hat_k(passes_per_case(asked, passed), len(runs)),
        failed_cases=tuple(score for score in scores if not score.passes()),
        not_in_the_key=not_in_the_key(key, runs),
    )

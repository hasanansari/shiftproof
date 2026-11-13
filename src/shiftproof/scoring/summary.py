"""Adds up scored cases, for each run and for all runs together."""

from collections import Counter
from collections.abc import Callable, Iterable, Sequence

from shiftproof.cases.key import KeyEntry
from shiftproof.cases.mutations import Family
from shiftproof.cases.targets import Margin
from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import (
    Answer,
    Claims,
    Meta,
    NoAnswer,
    Predictions,
    Run,
)
from shiftproof.scoring.score import CaseScore, FailureKind, score_case
from shiftproof.scoring.stats import pass_hat_k, wilson_interval
from shiftproof.scoring.usage import Prices, Usage, usage_of

NOT_IN_THE_RUN = NoAnswer(reason="the run has no entry for this case")
# The cases that no mutation touched have no family and no margin.
UNCHANGED = "unchanged"


class Rate(FrozenModel):
    """The interval rests on the number of cases.

    Asking about the same case again adds an attempt and tells nothing about other
    cases, so it must not make the interval narrower.
    """

    count: int
    attempts: int
    cases: int
    rate: float
    low: float
    high: float


class Verdicts(FrozenModel):
    """Counts the cases that have an answer. The others fail and are counted apart."""

    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int
    precision: float | None
    recall: float | None
    false_positive_rate: Rate | None


class Scores(FrozenModel):
    cases: int
    verdict: Rate
    located: Rate
    exact: Rate
    verdicts: Verdicts
    exact_by_family: dict[str, Rate]
    exact_by_margin: dict[str, Rate]
    failures: dict[FailureKind, int]


class UnknownCase(FrozenModel):
    run: int
    id: str


class ScoreReport(FrozenModel):
    meta: Meta | None
    cases_not_asked: int
    usage: Usage | None
    runs: tuple[Scores, ...]
    all_runs: Scores
    pass_hat_k: tuple[float, ...]
    failed_cases: tuple[CaseScore, ...]
    not_in_the_key: tuple[UnknownCase, ...]


def _rate(scores: Sequence[CaseScore], counts: Callable[[CaseScore], bool]) -> Rate:
    count, cases = sum(map(counts, scores)), len({score.key.id for score in scores})
    rate = count / len(scores)
    low, high = wilson_interval(rate, cases)
    return Rate(
        count=count, attempts=len(scores), cases=cases, rate=rate, low=low, high=high
    )


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _verdicts(scores: Sequence[CaseScore]) -> Verdicts:
    answered = [score for score in scores if isinstance(score.answer, Claims)]
    clean = [score for score in answered if not score.has_violation()]
    violating = [score for score in answered if score.has_violation()]
    found = sum(score.verdict for score in violating)
    false_alarms = sum(not score.verdict for score in clean)
    return Verdicts(
        true_positives=found,
        false_positives=false_alarms,
        false_negatives=len(violating) - found,
        true_negatives=len(clean) - false_alarms,
        precision=_share(found, found + false_alarms),
        recall=_share(found, len(violating)),
        false_positive_rate=(
            _rate(clean, lambda score: not score.verdict) if clean else None
        ),
    )


def _exact_by(
    scores: Sequence[CaseScore],
    names: Iterable[str],
    name_of: Callable[[KeyEntry], str | None],
) -> dict[str, Rate]:
    groups = {
        name: [score for score in scores if (name_of(score.key) or UNCHANGED) == name]
        for name in (*names, UNCHANGED)
    }
    return {
        name: _rate(group, CaseScore.is_exact)
        for name, group in groups.items()
        if group
    }


def _summarise(scores: Sequence[CaseScore]) -> Scores:
    failures = Counter(score.failure for score in scores)
    return Scores(
        cases=len({score.key.id for score in scores}),
        verdict=_rate(scores, lambda score: score.verdict),
        located=_rate(scores, lambda score: score.located),
        exact=_rate(scores, CaseScore.is_exact),
        verdicts=_verdicts(scores),
        exact_by_family=_exact_by(scores, Family, lambda entry: entry.family),
        exact_by_margin=_exact_by(scores, Margin, lambda entry: entry.margin),
        failures={kind: failures[kind] for kind in FailureKind},
    )


def _score_run(number: int, key: Sequence[KeyEntry], run: Run) -> list[CaseScore]:
    return [
        score_case(number, entry, run.get(entry.id, NOT_IN_THE_RUN)) for entry in key
    ]


def _exact_runs_per_case(
    key: Sequence[KeyEntry], scores: Iterable[CaseScore]
) -> list[int]:
    exact = Counter(score.key.id for score in scores if score.is_exact())
    return [exact[entry.id] for entry in key]


def _not_in_the_key(
    key: Sequence[KeyEntry], runs: Sequence[Run]
) -> tuple[UnknownCase, ...]:
    known = {entry.id for entry in key}
    return tuple(
        UnknownCase(run=number, id=case_id)
        for number, run in enumerate(runs, start=1)
        for case_id in run
        if case_id not in known
    )


def _asked(key: Sequence[KeyEntry], meta: Meta | None) -> Sequence[KeyEntry]:
    if meta is None:
        return key
    first = {*sorted(entry.id for entry in key)[: meta.cases]}
    return [entry for entry in key if entry.id in first]


def score_runs(
    key: Sequence[KeyEntry],
    predictions: Predictions[Answer],
    prices: Prices | None = None,
) -> ScoreReport:
    asked, runs = _asked(key, predictions.meta), predictions.runs
    by_run = [
        _score_run(number, asked, run) for number, run in enumerate(runs, start=1)
    ]
    scores = [score for run in by_run for score in run]
    together, tokens = _summarise(scores), predictions.tokens
    return ScoreReport(
        meta=predictions.meta,
        cases_not_asked=len(key) - len(asked),
        usage=usage_of(tokens, together.exact.count, prices) if tokens else None,
        runs=tuple(map(_summarise, by_run)),
        all_runs=together,
        pass_hat_k=pass_hat_k(_exact_runs_per_case(asked, scores), len(runs)),
        failed_cases=tuple(score for score in scores if not score.is_exact()),
        not_in_the_key=_not_in_the_key(key, runs),
    )

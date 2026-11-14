"""Runs every method that needs no model on one set of sick calls."""

from collections import Counter
from collections.abc import Sequence

from shiftproof.cover.answers import CoverPredictions
from shiftproof.cover.key import Bucket, CoverKeyEntry
from shiftproof.cover.methods import (
    CoverMethod,
    MethodKind,
    baselines,
    probes,
    solver,
)
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import CoverScores, score_covers
from shiftproof.model import FrozenModel


class CoverMethodScore(FrozenModel):
    name: str
    kind: MethodKind
    runs: int
    scores: CoverScores
    pass_hat_k: tuple[float, ...]


class CoverComparison(FrozenModel):
    cases: int
    buckets: dict[Bucket, int]
    methods: tuple[CoverMethodScore, ...]


def score_method(
    method: CoverMethod,
    key: Sequence[CoverKeyEntry],
    situations: Sequence[Situation],
) -> CoverMethodScore:
    report = score_covers(key, CoverPredictions(method.answer_all(situations)))
    return CoverMethodScore(
        name=method.name,
        kind=method.kind,
        runs=method.runs,
        scores=report.all_runs,
        pass_hat_k=report.pass_hat_k,
    )


def compare_cover_methods(
    key: Sequence[CoverKeyEntry], situations: Sequence[Situation]
) -> CoverComparison:
    buckets = Counter(entry.bucket for entry in key)
    return CoverComparison(
        cases=len(key),
        buckets={bucket: buckets[bucket] for bucket in Bucket},
        methods=tuple(
            score_method(method, key, situations)
            for method in (*baselines(), *probes(), solver())
        ),
    )

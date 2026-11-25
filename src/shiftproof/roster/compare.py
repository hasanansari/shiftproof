"""Runs every method that needs no model on one set of weeks."""

from collections import Counter
from collections.abc import Sequence

from shiftproof.model import FrozenModel
from shiftproof.roster.answers import RosterPredictions
from shiftproof.roster.key import Band, RosterCase
from shiftproof.roster.methods import (
    MethodKind,
    RosterMethod,
    baselines,
    probes,
    reference,
)
from shiftproof.roster.summary import RosterScores, score_rosters


class RosterMethodScore(FrozenModel):
    name: str
    kind: MethodKind
    runs: int
    scores: RosterScores
    pass_hat_k: tuple[float, ...]


class RosterComparison(FrozenModel):
    cases: int
    bands: dict[Band, int]
    methods: tuple[RosterMethodScore, ...]


def score_method(
    method: RosterMethod, cases: Sequence[RosterCase]
) -> RosterMethodScore:
    answers = method.answer_all([case.brief for case in cases])
    report = score_rosters(cases, RosterPredictions(answers))
    return RosterMethodScore(
        name=method.name,
        kind=method.kind,
        runs=method.runs,
        scores=report.all_runs,
        pass_hat_k=report.pass_hat_k,
    )


def compare_roster_methods(cases: Sequence[RosterCase]) -> RosterComparison:
    bands = Counter(case.key.band for case in cases)
    methods = (*baselines(), *probes(), reference(case.key for case in cases))
    return RosterComparison(
        cases=len(cases),
        bands={band: bands[band] for band in Band},
        methods=tuple(score_method(method, cases) for method in methods),
    )

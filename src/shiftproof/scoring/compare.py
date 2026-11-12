"""Runs every baseline and probe on one set of cases."""

from collections.abc import Sequence

from shiftproof.cases.key import KeyEntry
from shiftproof.model import FrozenModel, Rota
from shiftproof.scoring.answers import Predictions
from shiftproof.scoring.baselines import Method, baselines
from shiftproof.scoring.probes import probes
from shiftproof.scoring.summary import Scores, score_runs


class MethodScore(FrozenModel):
    name: str
    is_probe: bool
    runs: int
    scores: Scores
    pass_hat_k: tuple[float, ...]


class Comparison(FrozenModel):
    cases: int
    clean_cases: int
    methods: tuple[MethodScore, ...]


def _score_method(
    method: Method, key: Sequence[KeyEntry], rotas: Sequence[Rota]
) -> MethodScore:
    report = score_runs(key, Predictions(method.answer_all(rotas)))
    return MethodScore(
        name=method.name,
        is_probe=method.is_probe,
        runs=method.runs,
        scores=report.all_runs,
        pass_hat_k=report.pass_hat_k,
    )


def compare_methods(key: Sequence[KeyEntry], rotas: Sequence[Rota]) -> Comparison:
    return Comparison(
        cases=len(key),
        clean_cases=sum(not entry.answer for entry in key),
        methods=tuple(
            _score_method(method, key, rotas) for method in (*baselines(), *probes())
        ),
    )

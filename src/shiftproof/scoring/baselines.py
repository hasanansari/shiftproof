"""Ways to answer without knowing the rules, to compare an agent with.

A baseline is given rotas and has no way to be given the key.
"""

from collections.abc import Callable, Iterable, Sequence
from datetime import date
from random import Random
from typing import NamedTuple

from shiftproof.cases.draws import pick
from shiftproof.model import Rota
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.scoring.answers import Claim, Claims, Run

Baseline = Callable[[Rota], Sequence[Claim]]

RANDOM_SEED = 1
RANDOM_RUNS = 5


class Method(NamedTuple):
    name: str
    answer: Baseline
    runs: int = 1
    is_probe: bool = False

    def answer_all(self, rotas: Sequence[Rota]) -> tuple[Run, ...]:
        return tuple(
            {rota.id: Claims(claims=tuple(self.answer(rota))) for rota in rotas}
            for _ in range(self.runs)
        )


def claim_nothing(_: Rota) -> Sequence[Claim]:
    return ()


def every_rule_at(places: Iterable[tuple[str, date]]) -> list[Claim]:
    return [
        Claim(rule_id=rule_id, employee_id=employee_id, business_date=day)
        for employee_id, day in places
        for rule_id in registered_rule_ids()
    ]


def claim_everything(rota: Rota) -> Sequence[Claim]:
    """Every rule for every date on which someone starts a shift."""
    return every_rule_at(
        (shift.employee_id, rota.business_date(shift)) for shift in rota.shifts
    )


def guess_with(random: Random) -> Baseline:
    def guess(rota: Rota) -> Sequence[Claim]:
        is_clean = pick((True, False), random)
        return () if is_clean else [pick(claim_everything(rota), random)]

    return guess


def baselines() -> tuple[Method, ...]:
    # Built anew on each call, because the random one uses up its numbers.
    return (
        Method("null", claim_nothing),
        Method("flag_all", claim_everything),
        Method("random", guess_with(Random(RANDOM_SEED)), runs=RANDOM_RUNS),
    )

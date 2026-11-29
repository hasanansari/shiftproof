"""Applies mutations, and keeps only the ones the checker agrees with completely."""

from collections.abc import Sequence
from contextlib import suppress
from datetime import date
from random import Random

from shiftproof.cases.draws import pick, shuffled
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.key import KeyEntry
from shiftproof.cases.mutations import (
    AT_A_LIMIT,
    LAWFUL_SEVEN_DAYS,
    VIOLATIONS,
    Expectation,
    Mutated,
    Mutation,
)
from shiftproof.cases.spec import RotaSpec
from shiftproof.cases.targets import Target
from shiftproof.checker import check_rota
from shiftproof.model import Rota

# The second of the two young workers is 17, and only they can work too long a day.
BASE = RotaSpec(
    seed=0, employees=6, weeks=2, first_monday=date(2026, 11, 2), young_workers=2
)
BASE_SEEDS = range(10**9)
# Two base rotas in three have no week that can lawfully be filled, and at most one in
# eight lacks a target for another mutation. A search that fails 100 times has another
# cause and should stop.
BASES_TO_TRY = 100
# One violation in seven has a week of seven working days. A copy has four lawful cases,
# so this gives one lawful case in seven such a week as well (decision 223).
LAWFUL_SEVEN_DAYS_SHARE = 4 / 7


class DisagreementError(Exception):
    """A mutation and the rule it aims at give different answers, so one is wrong."""


class NoTargetError(Exception):
    """The rota has nothing that the mutation can be made to."""


class Case(KeyEntry):
    rota: Rota


def _found_in(rota: Rota) -> tuple[Expectation, ...]:
    return tuple(
        Expectation(
            rule_id=finding.rule_id,
            severity=finding.severity,
            employee_id=finding.employee_id,
            business_date=finding.business_date,
        )
        for finding in check_rota(rota).findings
    )


def _described(answer: Sequence[Expectation]) -> str:
    findings = (
        f"{each.severity} {each.employee_id} {each.business_date} {each.rule_id}"
        for each in answer
    )
    return " and ".join(findings) or "no finding"


def _require_agreement(
    mutation: Mutation, mutated: Mutated, found: Sequence[Expectation]
) -> None:
    own = tuple(each for each in found if each.rule_id == mutation.family)
    if own != mutated.answer:
        raise DisagreementError(
            f"{mutated.rota.id}, {mutation.family} {mutation.margin}: "
            f"the mutation expects {_described(mutated.answer)}, "
            f"the checker returns {_described(found)}"
        )


def _from_a_random_start(targets: Sequence[Target], random: Random) -> list[Target]:
    if not targets:
        return []
    start = pick(range(len(targets)), random)
    return [*targets[start:], *targets[:start]]


def mutate(rota: Rota, mutation: Mutation, random: Random) -> Mutated:
    targets = mutation.targets(rota, random)
    for target in _from_a_random_start(targets, random):
        mutated = mutation.apply(rota, target)
        found = _found_in(mutated.rota)
        _require_agreement(mutation, mutated, found)
        if found == mutated.answer:
            return mutated
    raise NoTargetError(
        f"{rota.id}, {mutation.family} {mutation.margin}: "
        f"none of {len(targets)} targets causes only the intended answer. "
        f"It needs {mutation.needs}"
    )


def _base_rota(case_id: str, random: Random) -> Rota:
    spec = BASE.model_copy(update={"seed": pick(BASE_SEEDS, random)})
    # A generated id holds the seed, so anyone could rebuild the clean rota from it.
    return generate_rota(spec).model_copy(update={"id": case_id})


def _mutate_some_base(case_id: str, mutation: Mutation, random: Random) -> Mutated:
    for _ in range(BASES_TO_TRY - 1):
        with suppress(NoTargetError):
            return mutate(_base_rota(case_id, random), mutation, random)
    return mutate(_base_rota(case_id, random), mutation, random)


def _build_case(case_id: str, mutation: Mutation | None, random: Random) -> Case:
    if mutation is None:
        rota = _base_rota(case_id, random)
        return Case(id=case_id, family=None, margin=None, answer=(), rota=rota)
    rota, answer = _mutate_some_base(case_id, mutation, random)
    return Case(
        id=case_id,
        family=mutation.family,
        margin=mutation.margin,
        answer=answer,
        rota=rota,
    )


def _lawful_changes(random: Random) -> list[Mutation]:
    at_a_limit = shuffled(AT_A_LIMIT, random)
    if random.random() < LAWFUL_SEVEN_DAYS_SHARE:
        return [LAWFUL_SEVEN_DAYS, *at_a_limit[1:]]
    return at_a_limit


def build_cases(seed: int, copies: int) -> tuple[Case, ...]:
    """Each copy has one clean case, seven violations and three lawful changes."""
    random = Random(seed)
    kinds = [
        kind
        for _ in range(copies)
        for kind in (None, *VIOLATIONS, *_lawful_changes(random))
    ]
    order = shuffled(kinds, random)
    return tuple(
        _build_case(f"case-{number:03}", mutation, random)
        for number, mutation in enumerate(order, start=1)
    )

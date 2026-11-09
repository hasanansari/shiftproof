"""Applies mutations, and keeps only the ones the checker agrees with completely."""

from collections.abc import Sequence
from random import Random

from shiftproof.cases.draws import pick
from shiftproof.cases.mutations import Expectation, Mutated, Mutation
from shiftproof.cases.targets import Target
from shiftproof.checker import check_rota
from shiftproof.model import Rota


class DisagreementError(Exception):
    """A mutation and the rule it aims at give different answers, so one is wrong."""


class NoTargetError(Exception):
    """The rota has nothing that the mutation can be made to."""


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
    targets = mutation.targets(rota)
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

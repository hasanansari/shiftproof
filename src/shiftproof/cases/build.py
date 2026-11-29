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
    VIOLATIONS_PAST_A_LIMIT,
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
# five lacks a target for another mutation. A search that fails 100 times has another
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


def _without_a_target(rota: Rota, mutation: Mutation, tried: int) -> NoTargetError:
    return NoTargetError(
        f"{rota.id}, {mutation.family} {mutation.margin}: "
        f"none of {tried} targets causes only the intended answer. "
        f"It needs {mutation.needs}"
    )


def mutate(rota: Rota, mutation: Mutation, random: Random) -> Mutated:
    targets = mutation.targets(rota, random)
    for target in _from_a_random_start(targets, random):
        mutated = mutation.apply(rota, target)
        found = _found_in(mutated.rota)
        _require_agreement(mutation, mutated, found)
        if found == mutated.answer:
            return mutated
    raise _without_a_target(rota, mutation, len(targets))


def _base_rota(case_id: str, random: Random) -> Rota:
    spec = BASE.model_copy(update={"seed": pick(BASE_SEEDS, random)})
    # A generated id holds the seed, so anyone could rebuild the clean rota from it.
    return generate_rota(spec).model_copy(update={"id": case_id})


def _violation_to_match(kind: Mutation | None, random: Random) -> Mutation | None:
    """The violation that the base rota of a lawful case has to have a target for.

    Not every base rota has one, for example for a break of 19 or 29 minutes. If lawful
    cases started from any rota, that would tell them apart (decision 225). A week of
    seven days is matched by LAWFUL_SEVEN_DAYS_SHARE.
    """
    if kind is None or kind in AT_A_LIMIT:
        return pick(VIOLATIONS_PAST_A_LIMIT, random)
    return None


def _change_a_base(
    case_id: str, kind: Mutation | None, to_match: Mutation | None, random: Random
) -> Mutated:
    base = _base_rota(case_id, random)
    if to_match is not None and not to_match.targets(base, random):
        raise _without_a_target(base, to_match, 0)
    return Mutated(base, ()) if kind is None else mutate(base, kind, random)


def _change_some_base(case_id: str, kind: Mutation | None, random: Random) -> Mutated:
    to_match = _violation_to_match(kind, random)
    for _ in range(BASES_TO_TRY - 1):
        with suppress(NoTargetError):
            return _change_a_base(case_id, kind, to_match, random)
    return _change_a_base(case_id, kind, to_match, random)


def _build_case(case_id: str, kind: Mutation | None, random: Random) -> Case:
    rota, answer = _change_some_base(case_id, kind, random)
    return Case(
        id=case_id,
        family=kind.family if kind else None,
        margin=kind.margin if kind else None,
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
        _build_case(f"case-{number:03}", kind, random)
        for number, kind in enumerate(order, start=1)
    )

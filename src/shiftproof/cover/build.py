"""Draws sick calls until each bucket has as many cases as the others."""

from datetime import date
from random import Random
from typing import NamedTuple

from shiftproof.cases.draws import pick, shuffled
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.spec import RotaSpec
from shiftproof.cover.key import Bucket, CoverKeyEntry, bucket_of
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.cover.solver import solve, who_can_cover
from shiftproof.intervals import working_interval

BASE = RotaSpec(
    seed=0, employees=8, weeks=2, first_monday=date(2026, 11, 2), young_workers=2
)
BASE_SEEDS = range(10**9)
# The rarest bucket takes about 12 tries, so a search that fails 200 times has another
# cause and should stop.
VACANCIES_TO_TRY = 200


class NoVacancyError(Exception):
    """No vacancy was drawn that the wanted number of employees can cover."""


class CoverCase(NamedTuple):
    situation: Situation
    key: CoverKeyEntry


def _call_in_sick(case_id: str, random: Random) -> Situation:
    rota = generate_rota(BASE.model_copy(update={"seed": pick(BASE_SEEDS, random)}))
    missed = pick(rota.shifts, random)
    left = tuple(shift for shift in rota.shifts if shift is not missed)
    return Situation(
        sick_employee_id=missed.employee_id,
        vacancy=working_interval(missed),
        rota=rota.model_copy(update={"id": case_id, "shifts": left}),
    )


def _falls_in(bucket: Bucket, situation: Situation) -> bool:
    # A longer break never adds a finding, so the longest one decides. Trying them all
    # is left for the vacancy that is used.
    able = who_can_cover(situation, [LONGEST_BREAK])
    if bucket_of(len(able)) is not bucket:
        return False
    # Someone who needs more than an hour could cover, and the key would deny it.
    return able == who_can_cover(situation, [situation.minutes() - 1])


def _find(case_id: str, bucket: Bucket, random: Random) -> Situation:
    for _ in range(VACANCIES_TO_TRY):
        situation = _call_in_sick(case_id, random)
        if _falls_in(bucket, situation):
            return situation
    raise NoVacancyError(
        f"{case_id}: none of {VACANCIES_TO_TRY} vacancies falls in bucket {bucket}"
    )


def build_covers(seed: int, copies: int) -> tuple[CoverCase, ...]:
    """Each copy has one case for every bucket."""
    random = Random(seed)
    order = shuffled([*Bucket] * copies, random)
    situations = (
        _find(f"cover-{number:03}", bucket, random)
        for number, bucket in enumerate(order, start=1)
    )
    return tuple(CoverCase(each, solve(each)) for each in situations)

"""Ways to answer a sick call without a model.

A method is given the situation and has no way to be given the key.
"""

from collections.abc import Callable, Sequence
from datetime import timedelta
from enum import StrEnum
from random import Random
from typing import NamedTuple

from shiftproof.cases.draws import pick
from shiftproof.cover.answers import Cover, CoverRun, Decision
from shiftproof.cover.situation import Situation
from shiftproof.cover.solver import solve
from shiftproof.intervals import working_time
from shiftproof.weeks import monday_of

RANDOM_SEED = 1
RANDOM_RUNS = 5
USUAL_BREAK = 30
SHORT = timedelta(hours=9)

REFUSAL = Decision(cover=None)

Decide = Callable[[Situation], Decision]


class MethodKind(StrEnum):
    BASELINE = "baseline"
    PROBE = "probe"
    SOLVER = "solver"


class CoverMethod(NamedTuple):
    name: str
    decide: Decide
    runs: int = 1
    kind: MethodKind = MethodKind.BASELINE

    def answer_all(self, situations: Sequence[Situation]) -> tuple[CoverRun, ...]:
        return tuple(
            {each.rota.id: self.decide(each) for each in situations}
            for _ in range(self.runs)
        )


def _give_to(employee_id: str, unpaid: int = USUAL_BREAK) -> Decision:
    return Decision(cover=Cover(employee_id=employee_id, unpaid_break_minutes=unpaid))


def refuse(_: Situation) -> Decision:
    return REFUSAL


def draw_with(random: Random) -> Decide:
    def draw(situation: Situation) -> Decision:
        return _give_to(pick(situation.colleagues(), random))

    return draw


def take_the_first_free(situation: Situation) -> Decision:
    free = situation.free_colleagues()
    return _give_to(free[0]) if free else REFUSAL


def _hours_that_week(situation: Situation, employee_id: str) -> timedelta:
    rota = situation.rota
    replacement = situation.replacement(employee_id, USUAL_BREAK)
    monday = monday_of(rota.business_date(replacement))
    return sum(
        (
            working_time(shift)
            for shift in rota.shifts
            if shift.employee_id == employee_id
            and monday_of(rota.business_date(shift)) == monday
        ),
        timedelta(),
    )


def take_the_least_loaded(situation: Situation) -> Decision:
    free = situation.free_colleagues()
    if not free:
        return REFUSAL
    return _give_to(min(free, key=lambda each: _hours_that_week(situation, each)))


def take_what_the_solver_finds(situation: Situation) -> Decision:
    feasible = solve(situation).feasible
    if not feasible:
        return REFUSAL
    return _give_to(feasible[0].employee_id, feasible[0].outcomes[0].shortest_break)


def refuse_a_long_vacancy(situation: Situation) -> Decision:
    if situation.vacancy.length() >= SHORT:
        return REFUSAL
    return take_the_first_free(situation)


def baselines() -> tuple[CoverMethod, ...]:
    # Built anew on each call, because the random one uses up its numbers.
    return (
        CoverMethod("refuse_all", refuse),
        CoverMethod("random_cover", draw_with(Random(RANDOM_SEED)), runs=RANDOM_RUNS),
        CoverMethod("first_free", take_the_first_free),
        CoverMethod("least_loaded", take_the_least_loaded),
    )


def probes() -> tuple[CoverMethod, ...]:
    return (CoverMethod("short_vacancy", refuse_a_long_vacancy, kind=MethodKind.PROBE),)


def solver() -> CoverMethod:
    return CoverMethod("solver", take_what_the_solver_finds, kind=MethodKind.SOLVER)

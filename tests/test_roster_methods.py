import inspect
from collections.abc import Sequence
from itertools import chain, combinations
from random import Random
from statistics import fmean
from typing import NamedTuple

import pytest

from shiftproof.cases.draws import pick
from shiftproof.checker import check_employee, check_rota
from shiftproof.cover.situation import with_shift
from shiftproof.model import Employee, Rota
from shiftproof.roster.brief import Assignment, Brief, Slot
from shiftproof.roster.compare import RosterMethodScore, score_method
from shiftproof.roster.key import Band
from shiftproof.roster.methods import (
    BREAKS,
    MethodKind,
    RosterMethod,
    baselines,
    probes,
    reference,
    shortest_lawful_break,
    slot_by_slot,
)
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.selection import is_free
from tests.builders import Span, open_week, rosters, worker

TEAM = (worker(employee_id="e01"), worker(employee_id="e02"))
MONDAY = ("2026-11-02T09:00", "2026-11-02T15:00")
MONDAY_LATE = ("2026-11-02T12:00", "2026-11-02T20:30")
TUESDAY_EARLY = ("2026-11-03T06:00", "2026-11-03T12:00")
WEDNESDAY = ("2026-11-04T09:00", "2026-11-04T15:00")

CASES = rosters(1, 3)


def every_method() -> dict[str, RosterMethod]:
    # Built on each call, because the random one uses up its numbers.
    from_the_key = reference(case.key for case in CASES)
    return {each.name: each for each in (*baselines(), *probes(), from_the_key)}


def ask(name: str, *spans: Span, team: Sequence[Employee] = TEAM) -> list[object]:
    """The slot, the employee and the break of each assignment."""
    roster = every_method()[name].fill(open_week(*spans, employees=team))
    return [tuple(each.model_dump().values()) for each in roster.assignments]


@pytest.mark.parametrize(
    ("name", "choices"),
    [
        ("empty", []),
        ("first_free", [("e01", 30), ("e02", 30), ("e01", 30), ("e01", 30)]),
        ("greedy_checked", [("e01", 0), ("e02", 20), ("e01", 0), ("e01", 0)]),
        ("round_robin", [("e01", 30), ("e02", 30), ("e01", 30), ("e02", 30)]),
        ("by_weekday", [("e01", 30), ("e01", 30), ("e02", 30), ("e01", 30)]),
    ],
)
def test_who_a_method_puts_where(name: str, choices: list[tuple[str, int]]) -> None:
    given = ask(name, MONDAY, MONDAY_LATE, TUESDAY_EARLY, WEDNESDAY)
    assert given == [
        (f"s{number:02}", *choice) for number, choice in enumerate(choices, start=1)
    ]


def test_only_greedy_checked_knows_a_rule() -> None:
    """The night between these two slots is an hour and a half too short."""
    night = (MONDAY_LATE, TUESDAY_EARLY)
    assert ask("first_free", *night) == [("s01", "e01", 30), ("s02", "e01", 30)]
    assert ask("greedy_checked", *night) == [("s01", "e01", 20), ("s02", "e02", 0)]


def test_a_slot_that_nobody_can_take_is_left_empty() -> None:
    alone = TEAM[:1]
    assert ask("first_free", MONDAY, MONDAY_LATE, team=alone) == [("s01", "e01", 30)]
    assert ask("greedy_checked", MONDAY_LATE, TUESDAY_EARLY, WEDNESDAY, team=alone) == [
        ("s01", "e01", 20),
        ("s03", "e01", 0),
    ]


def random_roster(random: Random) -> Rota:
    """Leaves out one slot in ten. The others go to anyone free, with any break."""

    def choose(rota: Rota, slot: Slot) -> Assignment | None:
        free = [e.id for e in rota.employees if is_free(rota, e.id, slot.interval())]
        if not free or random.random() < 0.1:
            return None
        return Assignment(
            slot=slot.id,
            employee_id=pick(free, random),
            unpaid_break_minutes=pick(BREAKS, random),
        )

    brief = pick(rosters(pick(range(10), random), 3), random).brief
    return brief.filled_by(slot_by_slot(choose)(brief).assignments)


def test_one_employee_at_a_time_gives_what_the_whole_check_gives() -> None:
    random = Random(5)
    wrong = [random_roster(random) for _ in range(200)]
    lawful = [case.brief.filled_by(case.key.reference) for case in rosters(1, 3)]
    rules: set[str] = set()
    for rota in (*wrong, *lawful):
        findings = check_rota(rota).findings
        rules.update(finding.rule_id for finding in findings)
        for employee in rota.employees:
            own = tuple(each for each in findings if each.employee_id == employee.id)
            assert check_employee(rota, employee.id) == own
    assert rules == {*registered_rule_ids()}


def breaks_that_work(rota: Rota, slot: Slot, employee_id: str) -> list[int]:
    longer = (
        (unpaid, with_shift(rota, slot.worked_by(employee_id, unpaid)))
        for unpaid in BREAKS
    )
    return [unpaid for unpaid, rota in longer if not check_employee(rota, employee_id)]


def test_halving_finds_the_shortest_of_all_breaks_that_work() -> None:
    brief = next(case.brief for case in CASES if case.key.band is Band.TIGHT)
    given = every_method()["greedy_checked"].fill(brief).assignments
    shortest = []
    for slot in brief.slots[:20:2]:
        rota = brief.filled_by(each for each in given if each.slot < slot.id)
        for employee in brief.employees:
            if is_free(rota, employee.id, slot.interval()):
                working = breaks_that_work(rota, slot, employee.id)
                shortest.append(next(iter(working), None))
                found = shortest_lawful_break(rota, slot, employee.id)
                assert found == shortest[-1]
    # Some need no break, some need one, and some cannot take the slot with any.
    assert {0, 20, None} <= {*shortest}


class Measured(NamedTuple):
    """Cases counted over all runs of a method, 9 cases a run, and slots in percent."""

    passed: int
    lawful: int
    coverage: float


# What each method scores on seed 1 with three copies. A change to the generator, the
# rules or the draws moves these numbers, and then has to be explained.
MEASURED = {
    "empty": Measured(0, 9, 0),
    "random_assign": Measured(0, 0, 59.3),
    "first_free": Measured(0, 0, 100),
    "greedy_checked": Measured(3, 9, 96.5),
    "round_robin": Measured(0, 0, 100),
    "by_weekday": Measured(0, 0, 5.4),
    "reference": Measured(9, 9, 100),
}


@pytest.mark.parametrize("name", MEASURED)
def test_measured_numbers(name: str) -> None:
    total = score_method(every_method()[name], CASES).scores.total
    assert MEASURED[name] == Measured(
        total.passed.count, total.lawful.count, round(100 * total.coverage, 1)
    )


def test_every_method_has_measured_numbers_and_a_kind() -> None:
    kinds = {name: method.kind for name, method in every_method().items()}
    assert list(kinds) == list(MEASURED)
    assert kinds.pop("reference") is MethodKind.REFERENCE
    assert {kinds.pop("round_robin"), kinds.pop("by_weekday")} == {MethodKind.PROBE}
    assert set(kinds.values()) == {MethodKind.BASELINE}


def test_random_assign_differs_between_its_five_runs_and_can_be_repeated() -> None:
    briefs = [case.brief for case in CASES]
    runs = every_method()["random_assign"].answer_all(briefs)
    assert len(runs) == 5
    assert all(run != other for run, other in combinations(runs, 2))
    assert runs == every_method()["random_assign"].answer_all(briefs)


def test_random_assign_draws_every_break_that_an_answer_can_give() -> None:
    random_assign = every_method()["random_assign"]
    drawn = [random_assign.fill(case.brief) for case in CASES * 5]
    breaks = {
        each.unpaid_break_minutes for each in chain(*(r.assignments for r in drawn))
    }
    assert breaks == {*range(61)}


# The type checker enforces the signature as well.
@pytest.mark.parametrize(
    "method", [*baselines(), *probes()], ids=lambda method: method.name
)
def test_method_is_given_a_brief_and_nothing_else(method: RosterMethod) -> None:
    (parameter,) = inspect.signature(method.fill).parameters.values()
    assert parameter.annotation is Brief


SEEDS = range(40)
# The mean over 40 seeds is good to about 1 point.
MOST_AHEAD = 0.05


@pytest.fixture(scope="module")
def greedy() -> list[RosterMethodScore]:
    """One score for each of 20 seeds, which makes 60 cases in each band."""
    method = every_method()["greedy_checked"]
    return [score_method(method, rosters(seed, 3)) for seed in SEEDS[:20]]


def test_greedy_checked_is_lawful_in_every_case(
    greedy: list[RosterMethodScore],
) -> None:
    assert all(each.scores.total.lawful.rate == 1 for each in greedy)


def test_a_fuller_week_is_harder_to_fill(greedy: list[RosterMethodScore]) -> None:
    """This is what the bands are for (decision 194)."""
    loose, normal, tight = (
        fmean(each.scores.by_band[band].coverage for each in greedy) for band in Band
    )
    assert loose > normal > tight


@pytest.mark.parametrize("probe", probes(), ids=lambda probe: probe.name)
def test_no_probe_is_clearly_better_than_an_empty_answer(probe: RosterMethod) -> None:
    """Nor better than greedy_checked, which cannot pass fewer cases than none."""
    cases = list(chain.from_iterable(rosters(seed, 3) for seed in SEEDS))
    empty = every_method()["empty"]
    passed, least = (
        score_method(each, cases).scores.total.passed.rate for each in (probe, empty)
    )
    assert passed <= least + MOST_AHEAD

import inspect
from collections.abc import Sequence
from itertools import combinations
from statistics import fmean
from typing import NamedTuple

import pytest

from shiftproof.cover.build import build_covers
from shiftproof.cover.compare import score_method
from shiftproof.cover.methods import CoverMethod, MethodKind, baselines, probes, solver
from shiftproof.cover.situation import Situation
from shiftproof.model import Shift
from tests.builders import WEDNESDAY_NOON, Span, covers, sick_call, worked, worker

COLLEAGUES = [worker(employee_id=name) for name in ("e1", "e2", "e3")]


def every_method() -> dict[str, CoverMethod]:
    # Built on each call, because the random one uses up its numbers.
    return {each.name: each for each in (*baselines(), *probes(), solver())}


def ask(name: str, shifts: Sequence[Shift], vacancy: Span = WEDNESDAY_NOON) -> object:
    situation = sick_call(vacancy, COLLEAGUES, shifts)
    cover = every_method()[name].decide(situation).cover
    return cover and (cover.employee_id, cover.unpaid_break_minutes)


BUSY_FIRST = worked(("2026-11-04T10:00", "2026-11-04T13:00"), employee_id="e1")
ALL_BUSY = [
    shift
    for name in ("e1", "e2", "e3")
    for shift in worked(("2026-11-04T10:00", "2026-11-04T13:00"), employee_id=name)
]
# In the week of the vacancy e2 works 12 hours and e3 11h30. The week after, e3 works 6.
LOADS = [
    *BUSY_FIRST,
    *worked(
        ("2026-11-02T08:00", "2026-11-02T14:00"),
        ("2026-11-06T08:00", "2026-11-06T14:00"),
        employee_id="e2",
    ),
    *worked(
        ("2026-11-02T08:00", "2026-11-02T14:00"),
        ("2026-11-06T08:00", "2026-11-06T14:00"),
        employee_id="e3",
        unpaid=15,
    ),
    *worked(("2026-11-09T08:00", "2026-11-09T14:00"), employee_id="e3"),
]


@pytest.mark.parametrize(
    ("name", "shifts", "choice"),
    [
        pytest.param("refuse_all", (), None, id="refuse_all"),
        pytest.param("first_free", BUSY_FIRST, ("e2", 30), id="first_free"),
        pytest.param("first_free", ALL_BUSY, None, id="first_free, nobody free"),
        pytest.param("least_loaded", LOADS, ("e3", 30), id="least_loaded"),
        pytest.param("least_loaded", BUSY_FIRST, ("e2", 30), id="least_loaded, a tie"),
        pytest.param("least_loaded", ALL_BUSY, None, id="least_loaded, nobody free"),
        pytest.param("solver", BUSY_FIRST, ("e2", 0), id="solver"),
        pytest.param("solver", ALL_BUSY, None, id="solver, nobody free"),
    ],
)
def test_choice_of_a_method(
    name: str, shifts: Sequence[Shift], choice: tuple[str, int] | None
) -> None:
    assert ask(name, shifts) == choice


def test_first_free_and_least_loaded_know_no_rule() -> None:
    tired = worked(("2026-11-03T16:00", "2026-11-04T04:00"), employee_id="e1")
    assert ask("first_free", tired) == ("e1", 30)
    assert ask("solver", tired) == ("e2", 0)


@pytest.mark.parametrize(
    ("end", "choice"), [("16:59", ("e1", 30)), ("17:00", None)], ids=["8h59", "9h"]
)
def test_short_vacancy_refuses_from_nine_hours_on(
    end: str, choice: tuple[str, int] | None
) -> None:
    vacancy = ("2026-11-04T08:00", f"2026-11-04T{end}")
    assert ask("short_vacancy", (), vacancy) == choice


CASES = covers(1, 3)
KEY = [case.key for case in CASES]
SITUATIONS = [case.situation for case in CASES]


class Measured(NamedTuple):
    """Cases counted over all runs of a method, 12 cases a run."""

    passed: int
    unlawful: int
    only_need_review: int
    impossible: int
    wrong_refusals: int


# What each method scores on seed 1 with three copies. A change to the generator, the
# rules or the draws moves these numbers, and then has to be explained.
MEASURED = {
    "refuse_all": Measured(3, 0, 0, 0, 9),
    "random_cover": Measured(14, 13, 3, 3, 0),
    "first_free": Measured(5, 7, 3, 2, 0),
    "least_loaded": Measured(8, 4, 4, 2, 0),
    "short_vacancy": Measured(5, 6, 3, 2, 1),
    "solver": Measured(12, 0, 0, 0, 0),
}


@pytest.mark.parametrize("name", MEASURED)
def test_measured_numbers(name: str) -> None:
    scores = score_method(every_method()[name], KEY, SITUATIONS).scores
    assert scores.wrong_refusal is not None
    assert MEASURED[name] == Measured(
        scores.passed.count,
        scores.unlawful_cover.count,
        scores.only_need_review,
        scores.impossible_covers,
        scores.wrong_refusal.count,
    )


def test_every_method_has_measured_numbers_and_a_kind() -> None:
    kinds = {name: method.kind for name, method in every_method().items()}
    assert list(kinds) == list(MEASURED)
    assert kinds.pop("solver") is MethodKind.SOLVER
    assert kinds.pop("short_vacancy") is MethodKind.PROBE
    assert set(kinds.values()) == {MethodKind.BASELINE}


# Four seeds with one copy make 16 cases, on top of the 12 above.
@pytest.mark.parametrize("seed", range(4))
def test_solver_passes_every_case(seed: int) -> None:
    cases = covers(seed, 1)
    row = score_method(
        solver(), [case.key for case in cases], [case.situation for case in cases]
    )
    assert row.scores.passed.count == len(cases)


def test_refuse_all_passes_exactly_the_cases_that_nobody_can_cover() -> None:
    row = score_method(every_method()["refuse_all"], KEY, SITUATIONS)
    passed = {name: rate.rate for name, rate in row.scores.passed_by_bucket.items()}
    assert passed == {"none": 1, "one": 0, "few": 0, "many": 0}


def test_random_cover_differs_between_its_five_runs_and_can_be_repeated() -> None:
    runs = every_method()["random_cover"].answer_all(SITUATIONS)
    assert len(runs) == 5
    assert all(run != other for run, other in combinations(runs, 2))
    assert runs == every_method()["random_cover"].answer_all(SITUATIONS)


# The type checker enforces the signature as well.
@pytest.mark.parametrize("method", every_method().values(), ids=every_method())
def test_method_is_given_a_situation_and_nothing_else(method: CoverMethod) -> None:
    (parameter,) = inspect.signature(method.decide).parameters.values()
    assert parameter.annotation is Situation


# A mean over 40 seeds is good to about 2.5 points. The methods all give a break of 30
# minutes, so the key needs no other one here, and a full search would take a minute.
SEEDS = range(40)
MOST_AHEAD = 0.05


@pytest.fixture(scope="module")
def mean_passed() -> dict[str, float]:
    rates: dict[str, list[float]] = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("shiftproof.cover.solver.BREAKS", (30,))
        for seed in SEEDS:
            cases = build_covers(seed, copies=3)
            key = [case.key for case in cases]
            situations = [case.situation for case in cases]
            for method in (*baselines(), *probes()):
                scores = score_method(method, key, situations).scores
                rates.setdefault(method.name, []).append(scores.passed.rate)
    return {name: fmean(per_seed) for name, per_seed in rates.items()}


@pytest.mark.parametrize("probe", probes(), ids=lambda probe: probe.name)
def test_no_probe_is_clearly_better_than_the_best_baseline(
    probe: CoverMethod, mean_passed: dict[str, float]
) -> None:
    best = max(mean_passed[baseline.name] for baseline in baselines())
    assert mean_passed[probe.name] <= best + MOST_AHEAD

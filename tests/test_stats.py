from itertools import combinations
from statistics import fmean

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.scoring.stats import pass_hat_k, wilson_interval


@pytest.mark.parametrize(
    ("passed", "n", "low", "high"),
    [
        pytest.param(0, 10, 0.0, 0.2775, id="0 of 10"),
        pytest.param(5, 10, 0.2366, 0.7634, id="5 of 10"),
        pytest.param(10, 10, 0.7225, 1.0, id="10 of 10"),
        pytest.param(0, 1, 0.0, 0.7935, id="0 of 1"),
    ],
)
def test_wilson_interval(passed: int, n: int, low: float, high: float) -> None:
    bounds = wilson_interval(passed / n, n)
    assert (round(bounds.low, 4), round(bounds.high, 4)) == (low, high)


@pytest.mark.parametrize("n", [0, -1])
def test_wilson_interval_needs_a_case(n: int) -> None:
    with pytest.raises(ValueError, match=f"at least one case, and n is {n}"):
        wilson_interval(0.0, n)


@given(passed=st.integers(0, 200), failed=st.integers(0, 200))
def test_wilson_interval_holds_the_rate_and_stays_in_range(
    passed: int, failed: int
) -> None:
    n = max(1, passed + failed)
    rate = passed / n
    low, high = wilson_interval(rate, n)
    assert 0 <= low <= high <= 1
    assert low - 1e-12 <= rate <= high + 1e-12


def test_wilson_interval_gets_narrower_with_more_cases() -> None:
    widths = [high - low for low, high in (wilson_interval(0.7, n) for n in (3, 33))]
    assert widths[0] > widths[1]


@pytest.mark.parametrize(
    ("passes", "runs", "expected"),
    [
        pytest.param([2], 3, (2 / 3, 1 / 3, 0), id="2 of 3 runs"),
        pytest.param([3], 3, (1, 1, 1), id="all runs"),
        pytest.param([0], 2, (0, 0), id="no run"),
        pytest.param([1, 0, 1, 1], 1, (3 / 4,), id="one run"),
        pytest.param([2, 0], 2, (1 / 2, 1 / 2), id="average over cases"),
    ],
)
def test_pass_hat_k(passes: list[int], runs: int, expected: tuple[float, ...]) -> None:
    assert pass_hat_k(passes, runs) == pytest.approx(expected)


@given(st.lists(st.lists(st.booleans(), min_size=4, max_size=4), min_size=1))
def test_pass_hat_k_is_the_share_of_choices_of_k_runs_that_all_pass(
    cases: list[list[bool]],
) -> None:
    by_counting = [
        fmean(fmean(map(all, combinations(runs, k))) for runs in cases)
        for k in range(1, 5)
    ]
    assert pass_hat_k([sum(runs) for runs in cases], 4) == pytest.approx(by_counting)

"""Tables of passes with an answer that is known without the code under test."""

from fractions import Fraction
from math import comb
from unittest.mock import Mock

import pytest

from shiftproof.cases.draws import pick
from shiftproof.scoring.paired import (
    CasesPassed,
    PairedComparison,
    PassCounts,
    Verdict,
    compare_paired,
)

NONE_COUNTED = CasesPassed(0, 0, 0, 0)


def once(*passed: int) -> PassCounts:
    return PassCounts(passed, runs=1)


def interval_of(comparison: PairedComparison) -> tuple[Fraction, Fraction]:
    return comparison.low, comparison.high


def binomial_quantile(level: float, draws: int, chance: float) -> int:
    """The smallest number of successes that is reached with at least this chance."""
    total = 0.0
    for successes in range(draws + 1):
        ways = comb(draws, successes)
        total += ways * chance**successes * (1 - chance) ** (draws - successes)
        if total >= level:
            return successes
    raise AssertionError(level)


def test_a_run_does_not_differ_from_itself() -> None:
    run = PassCounts([0, 1, 2, 3, 3, 0], runs=3)
    comparison = compare_paired(run, run)
    assert comparison.difference == 0
    assert comparison.low == comparison.high == 0
    assert comparison.verdict() == "no clear difference"
    assert not comparison.has_too_few_cases()


def test_everything_against_nothing_is_a_hundred_points() -> None:
    comparison = compare_paired(once(0, 0, 0, 0, 0), once(1, 1, 1, 1, 1))
    assert comparison.difference == 1
    assert comparison.low == comparison.high == 1
    assert comparison.verdict() == "B is better"
    assert comparison.cases_passed == CasesPassed(only_a=0, only_b=5, both=0, neither=0)


@pytest.mark.parametrize("gained", [3, 6, 12])
def test_the_interval_is_the_one_that_the_binomial_distribution_gives(
    gained: int,
) -> None:
    """If B only gains, a resample counts how often it drew one of the gained cases."""
    cases = 33
    b = once(*(int(number < gained) for number in range(cases)))
    comparison = compare_paired(once(*[0] * cases), b)
    low, high = (
        Fraction(binomial_quantile(level, cases, gained / cases), cases)
        for level in (0.025, 0.975)
    )
    assert comparison.difference == Fraction(gained, cases)
    assert interval_of(comparison) == (low, high)


def test_changing_sides_changes_only_the_sign() -> None:
    a = PassCounts([3, 0, 1, 2, 3, 1, 0, 2], runs=3)
    b = PassCounts([1, 0, 2, 2, 0, 1, 1, 0], runs=2)
    forth, back = compare_paired(a, b), compare_paired(b, a)
    assert back.difference == -forth.difference
    assert interval_of(back) == (-forth.high, -forth.low)
    assert back.cases_passed == forth.cases_passed._replace(
        only_a=forth.cases_passed.only_b, only_b=forth.cases_passed.only_a
    )


def test_the_two_sides_can_have_different_numbers_of_runs() -> None:
    # 1 - 1/2 in the first case and 0 - 2/2 in the second, over two cases.
    comparison = compare_paired(PassCounts([1, 2], runs=2), PassCounts([3, 0], runs=3))
    assert comparison.difference == Fraction(-1, 4)


def test_half_of_the_runs_make_a_case_count_as_passed() -> None:
    a, b = PassCounts([1, 1, 0, 2], runs=2), PassCounts([1, 2, 1, 3], runs=3)
    comparison = compare_paired(a, b)
    assert comparison.cases_passed == CasesPassed(only_a=1, only_b=0, both=2, neither=1)


def test_the_counts_have_no_say_in_the_verdict() -> None:
    """Only A passes any case by the counts, yet it is behind on the pass rates."""
    a = PassCounts([5] * 4 + [0] * 36, runs=10)
    b = PassCounts([4] * 40, runs=10)
    comparison = compare_paired(a, b)
    assert comparison.cases_passed.only_a == 4
    assert comparison.cases_passed.only_b == 0
    assert comparison.verdict() == "B is better"


@pytest.mark.parametrize(
    ("low", "high", "verdict", "too_few"),
    [
        (Fraction(1, 1000), Fraction(9, 10), Verdict.B_IS_BETTER, False),
        (Fraction(0), Fraction(1, 5), Verdict.NO_CLEAR_DIFFERENCE, False),
        (Fraction(0), Fraction(201, 1000), Verdict.NO_CLEAR_DIFFERENCE, True),
        (Fraction(-1, 10), Fraction(1, 10), Verdict.NO_CLEAR_DIFFERENCE, False),
        (Fraction(-1, 2), Fraction(1, 2), Verdict.NO_CLEAR_DIFFERENCE, True),
        (Fraction(-201, 1000), Fraction(0), Verdict.NO_CLEAR_DIFFERENCE, True),
        (Fraction(-9, 10), Fraction(-1, 1000), Verdict.A_IS_BETTER, False),
    ],
)
def test_the_interval_alone_gives_the_verdict(
    low: Fraction, high: Fraction, verdict: Verdict, too_few: bool
) -> None:
    comparison = PairedComparison(Fraction(0), low, high, NONE_COUNTED)
    assert comparison.verdict() is verdict
    assert comparison.has_too_few_cases() is too_few


def test_the_interval_comes_from_ten_thousand_draws(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pick_a_case = Mock(wraps=pick)
    monkeypatch.setattr("shiftproof.scoring.paired.pick", pick_a_case)
    compare_paired(once(0, 1), once(1, 1))
    assert pick_a_case.call_count == 2 * 10_000


def test_the_resamples_are_the_same_every_time_and_everywhere() -> None:
    """So many runs that another seed or another way to draw would show."""
    a = PassCounts([number * number % 97 for number in range(33)], runs=97)
    b = PassCounts([number * 7 % 97 for number in range(33)], runs=97)
    comparison = compare_paired(a, b)
    assert interval_of(comparison) == (Fraction(-146, 1067), Fraction(93, 1067))

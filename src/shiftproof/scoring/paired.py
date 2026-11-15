"""Compares two runs that answered the same cases, whatever the suite asks.

Each case is compared with itself, so a case that is hard for both sides does not blur
the difference between them.
"""

from collections.abc import Sequence
from enum import StrEnum
from fractions import Fraction
from random import Random
from typing import NamedTuple

from shiftproof.cases.draws import pick

RESAMPLES = 10_000
SEED = 0
# The lowest and the highest 2.5 percent, which leaves a 95 percent interval.
LEFT_OUT_AT_EACH_END = RESAMPLES * 25 // 1000
TOO_WIDE = Fraction(20, 100)


class PassCounts(NamedTuple):
    """In how many runs each case passed. Both sides list the cases in one order."""

    passes: Sequence[int]
    runs: int

    def mostly_passed(self) -> list[bool]:
        return [2 * passes >= self.runs for passes in self.passes]


class Verdict(StrEnum):
    A_IS_BETTER = "A is better"
    B_IS_BETTER = "B is better"
    NO_CLEAR_DIFFERENCE = "no clear difference"


class CasesPassed(NamedTuple):
    only_a: int
    only_b: int
    both: int
    neither: int


class PairedComparison(NamedTuple):
    """The pass rate of B minus that of A, with a 95 percent interval."""

    difference: Fraction
    low: Fraction
    high: Fraction
    cases_passed: CasesPassed

    def verdict(self) -> Verdict:
        if self.low > 0:
            return Verdict.B_IS_BETTER
        if self.high < 0:
            return Verdict.A_IS_BETTER
        return Verdict.NO_CLEAR_DIFFERENCE

    def has_too_few_cases(self) -> bool:
        is_unclear = self.verdict() is Verdict.NO_CLEAR_DIFFERENCE
        return is_unclear and self.high - self.low > TOO_WIDE


def _resampled_totals(differences: Sequence[int]) -> list[int]:
    random = Random(SEED)
    draws = range(len(differences))
    return sorted(
        sum(pick(differences, random) for _ in draws) for _ in range(RESAMPLES)
    )


def _cases_passed(a: PassCounts, b: PassCounts) -> CasesPassed:
    pairs = list(zip(a.mostly_passed(), b.mostly_passed(), strict=True))
    return CasesPassed(
        only_a=pairs.count((True, False)),
        only_b=pairs.count((False, True)),
        both=pairs.count((True, True)),
        neither=pairs.count((False, False)),
    )


def compare_paired(a: PassCounts, b: PassCounts) -> PairedComparison:
    # Whole numbers, in units of one run of A times one run of B. With fractions of 1,
    # rounding could turn a difference of nothing into a verdict.
    pairs = zip(a.passes, b.passes, strict=True)
    differences = [in_b * a.runs - in_a * b.runs for in_a, in_b in pairs]
    unit = len(differences) * a.runs * b.runs
    totals = _resampled_totals(differences)
    return PairedComparison(
        difference=Fraction(sum(differences), unit),
        low=Fraction(totals[LEFT_OUT_AT_EACH_END], unit),
        high=Fraction(totals[-1 - LEFT_OUT_AT_EACH_END], unit),
        cases_passed=_cases_passed(a, b),
    )

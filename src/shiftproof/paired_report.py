"""Turns the comparison of two runs into text, for every suite."""

from fractions import Fraction

from shiftproof.report_lines import not_asked_lines, origin_lines, with_count
from shiftproof.scoring.paired import CasesPassed, PairedComparison
from shiftproof.scoring.settings import Settings
from shiftproof.scoring.sides import Side
from shiftproof.wording import counted


def _side_lines(name: str, side: Side, with_settings: bool) -> list[str]:
    lines = [
        *origin_lines(side.meta, even_without_settings=with_settings),
        *not_asked_lines(side.cases_not_asked),
    ]
    return [name, *(f"  {line}" for line in lines)]


def _has_settings(side: Side) -> bool:
    return side.meta is not None and side.meta.settings != Settings()


def _sides_lines(a: Side, b: Side) -> list[str]:
    # If only one side had settings, a line that is missing would be easy to overlook.
    in_either = _has_settings(a) or _has_settings(b)
    return [*_side_lines("A", a, in_either), *_side_lines("B", b, in_either)]


def _points(share: Fraction) -> str:
    # Only nothing at all has no sign. A verdict can rest on less than 0.05 points.
    return f"{100 * float(share):+.1f}" if share else "0.0"


def _difference_line(comparison: PairedComparison) -> str:
    low, high = _points(comparison.low), _points(comparison.high)
    difference = _points(comparison.difference)
    return f"B minus A: {difference} points ({low} to {high})"


def _cases_lines(cases: CasesPassed) -> list[str]:
    return [
        f"cases passed by A only {cases.only_a}, by B only {cases.only_b}, "
        f"by both {cases.both}, by neither {cases.neither}",
        "  (a case counts as passed here if at least half of its runs passed)",
    ]


def _verdict_lines(comparison: PairedComparison) -> list[str]:
    if not comparison.has_too_few_cases():
        return [comparison.verdict()]
    return [comparison.verdict(), "the set is too small to tell, use more copies"]


def render_paired(a: Side, b: Side, comparison: PairedComparison, level: str) -> str:
    cases = counted(a.rate.cases, "case", "cases")
    lines = [
        *_sides_lines(a, b),
        "",
        f"{cases} compared on {level}, with 95% intervals",
        f"A passed: {with_count(a.rate)}",
        f"B passed: {with_count(b.rate)}",
        _difference_line(comparison),
        *_cases_lines(comparison.cases_passed),
        "",
        *_verdict_lines(comparison),
    ]
    return "\n".join(lines) + "\n"

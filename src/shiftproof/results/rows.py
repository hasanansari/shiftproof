"""What the table of results shows for each suite, in the words of its columns."""

from typing import NamedTuple

from shiftproof.cover.methods import MethodKind as CoverMethodKind
from shiftproof.cover.summary import CoverScores
from shiftproof.report_lines import percent, with_interval
from shiftproof.roster.methods import MethodKind as RosterMethodKind
from shiftproof.roster.summary import Tally
from shiftproof.roster_report import coverage_of
from shiftproof.scoring.repairs import Repairs
from shiftproof.scoring.summary import Scores
from shiftproof.scoring.usage import Usage, total_of

NOT_KNOWN = percent(None)

CLAIM_COLUMNS = ("verdict", "located", "exact", "false positives", "tokens per run")
COVER_COLUMNS = (
    "first attempt",
    "final attempt",
    "unlawful cover",
    "wrong refusal",
    "repaired",
    "mean attempts",
    "tokens per run",
)
ROSTER_COLUMNS = (
    "first attempt",
    "final attempt",
    "lawful",
    "coverage",
    "repaired",
    "mean attempts",
    "tokens per run",
)

# The other kinds are marked with their own names.
_MARKS: dict[str, str] = {
    CoverMethodKind.SOLVER: "made the key",
    RosterMethodKind.REFERENCE: "from the key",
}


class Row(NamedTuple):
    name: str
    rules: str
    runs: int
    cells: tuple[str, ...]


def method_row(name: str, kind: str, runs: int, cells: tuple[str, ...]) -> Row:
    return Row(f"{name} ({_MARKS.get(kind, kind)})", NOT_KNOWN, runs, cells)


def _tokens(usage: Usage | None) -> str:
    if usage is None:
        return NOT_KNOWN
    total, runs = total_of(usage.runs), len(usage.runs)
    return f"{total.input / runs:,.0f} in, {total.output / runs:,.0f} out"


def claim_cells(scores: Scores, usage: Usage | None = None) -> tuple[str, ...]:
    alarms = scores.verdicts.false_positive_rate
    rates = (scores.verdict, scores.located, scores.exact, alarms)
    return (*map(with_interval, rates), _tokens(usage))


def _repaired(repairs: Repairs | None) -> tuple[str, str]:
    if repairs is None:
        return NOT_KNOWN, NOT_KNOWN
    failed_first = repairs.passed_first.attempts - repairs.passed_first.count
    return f"{repairs.repaired} of {failed_first}", f"{repairs.mean_attempts:.1f}"


def cover_cells(
    scores: CoverScores, repairs: Repairs | None = None, usage: Usage | None = None
) -> tuple[str, ...]:
    first = repairs.passed_first if repairs else None
    rates = (first, scores.passed, scores.unlawful_cover, scores.wrong_refusal)
    return (*map(with_interval, rates), *_repaired(repairs), _tokens(usage))


def roster_cells(
    tally: Tally, repairs: Repairs | None = None, usage: Usage | None = None
) -> tuple[str, ...]:
    first = repairs.passed_first if repairs else None
    rates = (first, tally.passed, tally.lawful)
    return (
        *map(with_interval, rates),
        coverage_of(tally),
        *_repaired(repairs),
        _tokens(usage),
    )

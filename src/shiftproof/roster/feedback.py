"""Says what is wrong with a roster, and nothing about how to put it right."""

from collections.abc import Sequence
from itertools import chain

from shiftproof.report import finding_line
from shiftproof.roster.answers import RosterAnswer
from shiftproof.roster.brief import Brief
from shiftproof.roster.judge import Clash, Judgement, RosterFailure, judge
from shiftproof.scoring.answers import NoAnswer
from shiftproof.wording import on_one_line

# Without a single break there is a finding for almost every slot, and a week that is
# given to one employee can have over 90 overlaps.
LINES_SHOWN = 20

_ABOUT = {
    RosterFailure.UNKNOWN_SLOT: "slots that do not exist",
    RosterFailure.REPEATED_SLOT: "slots given more than once",
    RosterFailure.UNKNOWN_EMPLOYEE: "employees that do not exist",
    RosterFailure.INCOMPLETE: "slots left empty",
}


def _first_lines(lines: Sequence[str]) -> list[str]:
    left_out = len(lines) - LINES_SHOWN
    if left_out <= 0:
        return list(lines)
    return [*lines[:LINES_SHOWN], f"and {left_out} more"]


def _clash_line(clash: Clash) -> str:
    return f"{clash.employee_id} has {' and '.join(clash.slots)}, which overlap"


def _problem_lines(judged: Judgement) -> list[str]:
    overlaps = _first_lines([*map(_clash_line, judged.clashes)])
    lines = (
        overlaps
        if kind is RosterFailure.OVERLAP
        else [f"{_ABOUT[kind]}: {on_one_line(', '.join(ids))}"]
        for kind, ids in judged.problems.items()
    )
    return [*chain.from_iterable(lines)]


def what_is_wrong(brief: Brief, answer: RosterAnswer) -> str | None:
    """Nothing for an answer that passes, and only then."""
    if isinstance(answer, NoAnswer):
        first, *others = _first_lines(answer.reason.splitlines())
        lines = [f"the answer could not be read: {first}", *others]
    else:
        judged = judge(brief, answer)
        findings = _first_lines([*map(finding_line, judged.findings)])
        lines = [*_problem_lines(judged), *findings]
    return "\n".join(lines) + "\n" if lines else None

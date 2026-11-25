"""Turns briefs, their key and the scores of rosters into text."""

from collections import Counter
from collections.abc import Mapping, Sequence
from itertools import chain

from shiftproof.report import as_json, finding_line
from shiftproof.report_lines import (
    attempt_lines,
    failed_lines,
    failure_line,
    heading_lines,
    not_asked_lines,
    origin_lines,
    pass_hat_k_lines,
    percent,
    repair_lines,
    unknown_lines,
    usage_lines,
    with_count,
    with_interval,
)
from shiftproof.roster.brief import Brief
from shiftproof.roster.compare import RosterComparison, RosterMethodScore
from shiftproof.roster.key import Band, RosterCase
from shiftproof.roster.methods import MethodKind
from shiftproof.roster.score import RosterScore
from shiftproof.roster.summary import RosterReport, RosterScores, Tally
from shiftproof.scoring.answers import NoAnswer
from shiftproof.scoring.repairs import Repairs
from shiftproof.wording import counted, on_one_line

_MARKS = {MethodKind.BASELINE: "", MethodKind.PROBE: "*", MethodKind.REFERENCE: "+"}


def render_brief(brief: Brief) -> str:
    return as_json(brief.model_dump())


def render_roster_key(cases: Sequence[RosterCase]) -> str:
    return as_json([case.key.model_dump() for case in cases])


def _in_bands(sizes: Mapping[Band, int]) -> str:
    return ", ".join(f"{sizes[band]} {band}" for band in Band)


def summarise_rosters(cases: Sequence[RosterCase]) -> str:
    sizes = Counter(case.key.band for case in cases)
    return f"{counted(len(cases), 'case', 'cases')}: {_in_bands(sizes)}\n"


def coverage_of(tally: Tally) -> str:
    # Methods that leave a slot or two empty differ by less than a point.
    return f"{tally.coverage:.1%}"


def _run_line(scores: RosterScores) -> str:
    tally = scores.total
    passed, lawful = percent(tally.passed.rate), percent(tally.lawful.rate)
    return f"passed {passed}, lawful {lawful}, coverage {coverage_of(tally)}"


def _tally_lines(tally: Tally) -> list[str]:
    return [
        f"passed: {with_count(tally.passed)}",
        f"lawful: {with_count(tally.lawful)}",
        f"coverage: {coverage_of(tally)}",
        failure_line(tally.failures),
    ]


def _lines_of_both_attempts(repairs: Repairs, first: Tally, final: Tally) -> list[str]:
    return [
        *repair_lines(repairs, final.passed),
        f"lawful on the first attempt: {with_count(first.lawful)}",
        f"lawful on the final attempt: {with_count(final.lawful)}",
        f"coverage on the first attempt: {coverage_of(first)}",
        f"coverage on the final attempt: {coverage_of(final)}",
        failure_line(final.failures),
    ]


def _total_lines(report: RosterReport) -> list[str]:
    total = report.all_runs.total
    if report.repairs is None or report.first_attempt is None:
        return _tally_lines(total)
    return _lines_of_both_attempts(report.repairs, report.first_attempt, total)


def _band_lines(band: Band, tally: Tally, note: str) -> list[str]:
    heading = f"{band}, {counted(tally.cases, 'case', 'cases')}{note}"
    return [heading, *(f"  {line}" for line in _tally_lines(tally))]


def _what_went_wrong(score: RosterScore) -> list[str]:
    if isinstance(score.answer, NoAnswer):
        return [f"no answer: {on_one_line(score.answer.reason)}"]
    return [
        f"filled {score.filled} of {score.key.slots} slots",
        *(
            f"{kind}: {on_one_line(', '.join(ids))}"
            for kind, ids in score.problems.items()
        ),
        *map(finding_line, score.findings),
    ]


def _failed_case_lines(score: RosterScore) -> list[str]:
    entry = score.key
    return [
        f"{on_one_line(entry.id)}, run {score.run}, {entry.band}: {score.failure}",
        *(f"  {line}" for line in _what_went_wrong(score)),
        *attempt_lines(score.attempts),
    ]


def render_roster_scores(report: RosterReport) -> str:
    scores = report.all_runs
    note = ", all for the final answers" if report.repairs else ""
    lines = [
        *origin_lines(report.meta),
        *not_asked_lines(report.cases_not_asked),
        *heading_lines(
            scores.total.cases, [f"{_run_line(run)}{note}" for run in report.runs]
        ),
        *_total_lines(report),
        *pass_hat_k_lines(report.pass_hat_k),
        *chain.from_iterable(
            _band_lines(band, tally, note) for band, tally in scores.by_band.items()
        ),
        *usage_lines(report.usage),
        *failed_lines(list(map(_failed_case_lines, report.failed_cases))),
        *unknown_lines(len(report.not_in_the_key)),
    ]
    return "\n".join(lines) + "\n"


def _row(name: str, passed: str, lawful: str, *shares: str) -> str:
    cells = "".join(f"{share:<10}" for share in shares)
    return f"{name:<16}{passed:<17}{lawful:<17}{cells}".rstrip()


def _method_row(method: RosterMethodScore) -> str:
    total, by_band = method.scores.total, method.scores.by_band
    return _row(
        f"{method.name}{_MARKS[method.kind]}",
        with_interval(total.passed),
        with_interval(total.lawful),
        coverage_of(total),
        *(percent(tally.passed.rate) for tally in by_band.values()),
    )


def render_roster_comparison(comparison: RosterComparison) -> str:
    cases = counted(comparison.cases, "case", "cases")
    bands = [band for band, size in comparison.bands.items() if size]
    lines = [
        f"{cases}, {_in_bands(comparison.bands)}, with 95% intervals",
        "",
        _row("method", "passed", "lawful", "coverage", *bands),
        *map(_method_row, comparison.methods),
        "",
        f"{', '.join(bands)}: the share of the cases in that band that passed",
        "* a probe that looks for traces of how the cases were built",
        "+ the shifts that the slots were made from, which have to pass every case",
    ]
    return "\n".join(lines) + "\n"

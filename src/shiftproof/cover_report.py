"""Turns sick calls, their key and the scores of decisions into text."""

from collections import Counter
from collections.abc import Sequence

from shiftproof.cover.answers import CoverMeta, Decision
from shiftproof.cover.build import CoverCase
from shiftproof.cover.compare import CoverComparison, CoverMethodScore
from shiftproof.cover.key import Bucket, Candidate, Consequence, CoverKeyEntry
from shiftproof.cover.methods import MethodKind
from shiftproof.cover.repairs import Repairs
from shiftproof.cover.score import CoverScore
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import CoverReport, CoverScores
from shiftproof.report import as_json
from shiftproof.report_lines import (
    failed_lines,
    failure_line,
    group_lines,
    heading_lines,
    not_asked_lines,
    origin_lines,
    pass_hat_k_lines,
    percent,
    table_row,
    unknown_lines,
    usage_lines,
    with_count,
    with_interval,
)
from shiftproof.scoring.answers import NoAnswer
from shiftproof.scoring.summary import Rate
from shiftproof.wording import counted, on_one_line

_MARKS = {MethodKind.BASELINE: "", MethodKind.PROBE: "*", MethodKind.SOLVER: "+"}


def render_situation(situation: Situation) -> str:
    return as_json(situation.model_dump())


def render_cover_key(cases: Sequence[CoverCase]) -> str:
    return as_json([case.key.model_dump() for case in cases])


def _in_buckets(sizes: Counter[Bucket]) -> str:
    return ", ".join(f"{sizes[bucket]} {bucket}" for bucket in Bucket)


def summarise_covers(cases: Sequence[CoverCase]) -> str:
    sizes = Counter(case.key.bucket for case in cases)
    return f"{counted(len(cases), 'case', 'cases')}: {_in_buckets(sizes)}\n"


def _rates(scores: CoverScores) -> dict[str, Rate | None]:
    return {
        "passed": scores.passed,
        "unlawful cover rate": scores.unlawful_cover,
        "wrong refusal rate": scores.wrong_refusal,
    }


def _run_line(scores: CoverScores) -> str:
    rates = _rates(scores).items()
    return ", ".join(
        f"{name} {percent(rate.rate if rate else None)}" for name, rate in rates
    )


def _run_lines(report: CoverReport) -> list[str]:
    note = ", all for the final answers" if report.repairs else ""
    return [f"{_run_line(scores)}{note}" for scores in report.runs]


def _limit_lines(meta: CoverMeta | None) -> list[str]:
    if meta is None or meta.attempts is None:
        return []
    return [f"up to {counted(meta.attempts, 'attempt', 'attempts')} for each case"]


def _repair_lines(repairs: Repairs, final: Rate) -> list[str]:
    first = repairs.passed_first
    failed_first = first.attempts - first.count
    return [
        f"passed on the first attempt: {with_count(first)}",
        f"passed on the final attempt: {with_count(final)}",
        f"repaired: {repairs.repaired} of the {failed_first} that failed at first",
        f"mean number of attempts: {repairs.mean_attempts:.1f}",
    ]


def _rate_lines(report: CoverReport) -> list[str]:
    rates = _rates(report.all_runs)
    if report.repairs is None:
        return [f"{name}: {with_count(rate)}" for name, rate in rates.items()]
    _, *others = rates.items()
    return [
        *_repair_lines(report.repairs, report.all_runs.passed),
        *(f"{name}, final answer: {with_count(rate)}" for name, rate in others),
    ]


def _unlawful_lines(scores: CoverScores) -> list[str]:
    return [
        f"unlawful covers that only need review: {scores.only_need_review}",
        f"impossible covers, where nobody could: {scores.impossible_covers}",
    ]


def _working_breaks(candidate: Candidate) -> str:
    working = (each for each in candidate.outcomes if not each.findings)
    breaks = (f"{each.shortest_break}-{each.longest_break}" for each in working)
    return f"{candidate.employee_id} (break {', '.join(breaks)})"


def _key_line(entry: CoverKeyEntry) -> str:
    able = ", ".join(map(_working_breaks, entry.feasible))
    return f"  key: {on_one_line(able) or 'nobody'}"


def _found_lines(findings: Sequence[Consequence]) -> list[str]:
    if not findings:
        return []
    found = (
        f"{each.severity} {each.rule_id} {each.business_date}" for each in findings
    )
    return [f"  found: {', '.join(found)}"]


def _answer_line(answer: Decision | NoAnswer) -> str:
    if isinstance(answer, NoAnswer):
        return f"  no answer: {on_one_line(answer.reason)}"
    # A line break in an explanation could otherwise pass for a line of this report.
    quoted = f" {answer.explanation!r}" if answer.explanation is not None else ""
    if answer.cover is None:
        return f"  answered: nobody{quoted}"
    chosen, unpaid = answer.cover.employee_id, answer.cover.unpaid_break_minutes
    return f"  answered: {on_one_line(chosen)} (break {unpaid}){quoted}"


def _attempt_lines(attempts: Sequence[str]) -> list[str]:
    # The mark keeps a reply from passing for a line of this report.
    return [
        line
        for number, text in enumerate(attempts, start=1)
        for line in (
            f"  attempt {number} of {len(attempts)}:",
            *(f"    | {written}" for written in text.splitlines() or [""]),
        )
    ]


def _failed_case_lines(score: CoverScore) -> list[str]:
    entry = score.key
    return [
        f"{on_one_line(entry.id)}, run {score.run}, {entry.bucket}: {score.failure}",
        _key_line(entry),
        _answer_line(score.answer),
        *_found_lines(score.findings),
        *_attempt_lines(score.attempts),
    ]


def render_cover_scores(report: CoverReport) -> str:
    scores = report.all_runs
    lines = [
        *origin_lines(report.meta),
        *_limit_lines(report.meta),
        *not_asked_lines(report.cases_not_asked),
        *heading_lines(scores.cases, _run_lines(report)),
        *_rate_lines(report),
        *_unlawful_lines(scores),
        *pass_hat_k_lines(report.pass_hat_k),
        *group_lines("passed by bucket", scores.passed_by_bucket),
        failure_line(scores.failures),
        *usage_lines(report.usage),
        *failed_lines(list(map(_failed_case_lines, report.failed_cases))),
        *unknown_lines(len(report.not_in_the_key)),
    ]
    return "\n".join(lines) + "\n"


def _row(name: str, *rates: str) -> str:
    return table_row(name, *rates, name_width=16)


def _method_row(method: CoverMethodScore) -> str:
    rates = map(with_interval, _rates(method.scores).values())
    return _row(f"{method.name}{_MARKS[method.kind]}", *rates)


def render_cover_comparison(comparison: CoverComparison) -> str:
    cases = counted(comparison.cases, "case", "cases")
    lines = [
        f"{cases}, {_in_buckets(Counter(comparison.buckets))}, with 95% intervals",
        "",
        _row("method", "passed", "unlawful cover", "wrong refusal"),
        *map(_method_row, comparison.methods),
        "",
        "* a probe that looks for traces of how the cases were built",
        "+ the solver that made the key, which has to pass every case",
    ]
    return "\n".join(lines) + "\n"

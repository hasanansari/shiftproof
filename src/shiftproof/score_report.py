"""Turns the scores of claims into the text for the command line."""

from shiftproof.cases.key import KeyEntry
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
from shiftproof.scoring.answers import Claim, NoAnswer
from shiftproof.scoring.compare import Comparison, MethodScore
from shiftproof.scoring.score import CaseScore
from shiftproof.scoring.summary import UNCHANGED, Rate, ScoreReport, Scores, Verdicts
from shiftproof.wording import counted, on_one_line


def _levels(scores: Scores) -> dict[str, Rate]:
    return {
        "verdict": scores.verdict,
        "located": scores.located,
        "exact": scores.exact,
    }


def _run_line(scores: Scores) -> str:
    rates = _levels(scores).items()
    return ", ".join(f"{name} {percent(rate.rate)}" for name, rate in rates)


def _verdict_lines(verdicts: Verdicts) -> list[str]:
    alarms = with_count(verdicts.false_positive_rate)
    precision, recall = percent(verdicts.precision), percent(verdicts.recall)
    return [
        f"false positive rate on clean cases: {alarms}",
        f"true positives {verdicts.true_positives}, "
        f"false positives {verdicts.false_positives}, "
        f"false negatives {verdicts.false_negatives}, "
        f"true negatives {verdicts.true_negatives}",
        f"precision {precision}, recall {recall}",
    ]


def _claim_line(claim: Claim) -> str:
    place = on_one_line(" ".join(map(str, claim.place())))
    # A line break in an explanation could otherwise pass for a line of this report.
    quoted = f" {claim.explanation!r}" if claim.explanation is not None else ""
    return f"  claimed: {place}{quoted}"


def _said(score: CaseScore) -> list[str]:
    if isinstance(score.answer, NoAnswer):
        return [f"  no answer: {on_one_line(score.answer.reason)}"]
    return list(map(_claim_line, score.answer.claims)) or ["  claimed: nothing"]


def _key_line(entry: KeyEntry) -> str:
    places = (
        f"{each.rule_id} {each.employee_id} {each.business_date}"
        for each in entry.answer
    )
    return f"  key: {', '.join(places) or 'clean'}"


def _failed_case_lines(score: CaseScore) -> list[str]:
    entry = score.key
    kind = f"{entry.family} {entry.margin}" if entry.family else UNCHANGED
    heading = f"{on_one_line(entry.id)}, run {score.run}, {kind}: {score.failure}"
    return [heading, _key_line(entry), *_said(score)]


def render_scores(report: ScoreReport) -> str:
    scores = report.all_runs
    lines = [
        *origin_lines(report.meta),
        *not_asked_lines(report.cases_not_asked),
        *heading_lines(scores.cases, list(map(_run_line, report.runs))),
        *(f"{name}: {with_count(rate)}" for name, rate in _levels(scores).items()),
        *_verdict_lines(scores.verdicts),
        *pass_hat_k_lines(report.pass_hat_k),
        *group_lines("exact by family", scores.exact_by_family),
        *group_lines("exact by margin", scores.exact_by_margin),
        failure_line(scores.failures),
        *usage_lines(report.usage),
        *failed_lines(list(map(_failed_case_lines, report.failed_cases))),
        *unknown_lines(len(report.not_in_the_key)),
    ]
    return "\n".join(lines) + "\n"


def _method_row(method: MethodScore) -> str:
    scores = method.scores
    return table_row(
        f"{method.name}{'*' if method.is_probe else ''}",
        with_interval(scores.verdict),
        with_interval(scores.verdicts.false_positive_rate),
        with_interval(scores.located),
        with_interval(scores.exact),
    )


def render_comparison(comparison: Comparison) -> str:
    cases = counted(comparison.cases, "case", "cases")
    lines = [
        f"{cases}, {comparison.clean_cases} clean, with 95% intervals",
        "",
        table_row("method", "verdict", "false positives", "located", "exact"),
        *map(_method_row, comparison.methods),
        "",
        "* a probe that looks for traces of how the cases were built",
    ]
    return "\n".join(lines) + "\n"

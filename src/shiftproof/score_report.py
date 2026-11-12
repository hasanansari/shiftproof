"""Turns scores into the text for the command line."""

from collections.abc import Mapping

from shiftproof.cases.key import KeyEntry
from shiftproof.scoring.answers import Claim, Meta, NoAnswer, Tokens
from shiftproof.scoring.compare import Comparison, MethodScore
from shiftproof.scoring.score import CaseScore
from shiftproof.scoring.summary import UNCHANGED, Rate, ScoreReport, Scores, Verdicts
from shiftproof.scoring.usage import Cost, PassingCase, Usage
from shiftproof.wording import counted, on_one_line

FAILED_CASES_SHOWN = 5
WIDE_BELOW = 10


def _percent(share: float | None) -> str:
    return "n/a" if share is None else f"{share:.0%}"


def _with_interval(rate: Rate | None) -> str:
    if rate is None:
        return "n/a"
    return f"{_percent(rate.rate)} ({100 * rate.low:.0f}-{100 * rate.high:.0f})"


def _with_count(rate: Rate | None) -> str:
    counts = f", {rate.count} of {rate.attempts}" if rate else ""
    return f"{_with_interval(rate)}{counts}"


def _levels(scores: Scores) -> dict[str, Rate]:
    return {
        "verdict": scores.verdict,
        "located": scores.located,
        "exact": scores.exact,
    }


def _run_line(number: int, scores: Scores) -> str:
    rates = (f"{name} {_percent(rate.rate)}" for name, rate in _levels(scores).items())
    return f"run {number}: {', '.join(rates)}"


def _origin_lines(meta: Meta | None) -> list[str]:
    if meta is None:
        return []
    epochs = counted(meta.epochs, "epoch", "epochs")
    cases = counted(meta.cases, "case", "cases")
    return [
        f"model: {on_one_line(meta.model)}",
        f"prompt {on_one_line(meta.prompt_version)}, rules {meta.rules}, "
        f"{epochs} of {cases}",
    ]


def _not_asked_lines(report: ScoreReport) -> list[str]:
    if not report.cases_not_asked:
        return []
    others = counted(report.cases_not_asked, "case", "cases")
    return [f"not asked and not scored: {others} of the key"]


def _heading(report: ScoreReport) -> list[str]:
    cases = counted(report.all_runs.cases, "case", "cases")
    if len(report.runs) == 1:
        return [f"{cases}, 1 run, with 95% intervals"]
    return [
        f"{cases}, {len(report.runs)} runs",
        *(_run_line(number, run) for number, run in enumerate(report.runs, start=1)),
        "",
        f"all runs together, with 95% intervals for {cases}",
    ]


def _verdict_lines(verdicts: Verdicts) -> list[str]:
    alarms = _with_count(verdicts.false_positive_rate)
    precision, recall = _percent(verdicts.precision), _percent(verdicts.recall)
    return [
        f"false positive rate on clean cases: {alarms}",
        f"true positives {verdicts.true_positives}, "
        f"false positives {verdicts.false_positives}, "
        f"false negatives {verdicts.false_negatives}, "
        f"true negatives {verdicts.true_negatives}",
        f"precision {precision}, recall {recall}",
    ]


def _group_line(name: str, rate: Rate) -> str:
    note = ", so the interval is wide" if rate.cases < WIDE_BELOW else ""
    return f"  {name:<11}  {_with_interval(rate)}, n is {rate.cases}{note}"


def _group_lines(title: str, rates: Mapping[str, Rate]) -> list[str]:
    return [title, *(_group_line(name, rate) for name, rate in rates.items())]


def _failure_line(scores: Scores) -> str:
    kinds = (f"{count} {kind}" for kind, count in scores.failures.items() if count)
    return f"failures: {', '.join(kinds) or 'none'}"


def _pass_hat_k_lines(report: ScoreReport) -> list[str]:
    if len(report.runs) == 1:
        return []
    chances = enumerate(report.pass_hat_k, start=1)
    return [", ".join(f"pass^{k} {_percent(chance)}" for k, chance in chances)]


def _in_and_out(tokens: Tokens | PassingCase) -> str:
    return f"{tokens.input:,.0f} in, {tokens.output:,.0f} out"


def _cost_lines(cost: Cost | None) -> list[str]:
    if cost is None:
        return []
    return [
        f"cost per passing case: {cost.amount:.6f}, at your prices of "
        f"{cost.prices.input:g} in and {cost.prices.output:g} out per million tokens"
    ]


def _passing_case_lines(passing: PassingCase | None) -> list[str]:
    if passing is None:
        return ["tokens per passing case: n/a, no case passed"]
    tokens = f"tokens per passing case: {_in_and_out(passing)}"
    return [tokens, *_cost_lines(passing.cost)]


def _usage_lines(usage: Usage | None) -> list[str]:
    if usage is None:
        return []
    runs = enumerate(usage.runs, start=1)
    return [
        *(f"tokens in run {number}: {_in_and_out(run)}" for number, run in runs),
        *_passing_case_lines(usage.passing_case),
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


def _failed_lines(report: ScoreReport) -> list[str]:
    failed = report.failed_cases
    if not failed:
        return []
    shown = failed[:FAILED_CASES_SHOWN]
    return [
        "",
        f"{len(shown)} of {counted(len(failed), 'failed case', 'failed cases')}",
        *(line for score in shown for line in _failed_case_lines(score)),
    ]


def _unknown_lines(report: ScoreReport) -> list[str]:
    unknown = len(report.not_in_the_key)
    if not unknown:
        return []
    entries = counted(unknown, "answer", "answers")
    return ["", f"not scored: {entries} to a case that is not in the key"]


def render_scores(report: ScoreReport) -> str:
    scores = report.all_runs
    lines = [
        *_origin_lines(report.meta),
        *_not_asked_lines(report),
        *_heading(report),
        *(f"{name}: {_with_count(rate)}" for name, rate in _levels(scores).items()),
        *_verdict_lines(scores.verdicts),
        *_pass_hat_k_lines(report),
        *_group_lines("exact by family", scores.exact_by_family),
        *_group_lines("exact by margin", scores.exact_by_margin),
        _failure_line(scores),
        *_usage_lines(report.usage),
        *_failed_lines(report),
        *_unknown_lines(report),
    ]
    return "\n".join(lines) + "\n"


def render_as_json(report: ScoreReport | Comparison) -> str:
    return report.model_dump_json(indent=2) + "\n"


def _row(*cells: str) -> str:
    name, *rates = cells
    return f"{name:<14}{''.join(f'{rate:<17}' for rate in rates)}".rstrip()


def _method_row(method: MethodScore) -> str:
    scores = method.scores
    return _row(
        f"{method.name}{'*' if method.is_probe else ''}",
        _with_interval(scores.verdict),
        _with_interval(scores.verdicts.false_positive_rate),
        _with_interval(scores.located),
        _with_interval(scores.exact),
    )


def render_comparison(comparison: Comparison) -> str:
    cases = counted(comparison.cases, "case", "cases")
    lines = [
        f"{cases}, {comparison.clean_cases} clean, with 95% intervals",
        "",
        _row("method", "verdict", "false positives", "located", "exact"),
        *map(_method_row, comparison.methods),
        "",
        "* a probe that looks for traces of how the cases were built",
    ]
    return "\n".join(lines) + "\n"

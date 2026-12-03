"""The lines that the score reports of all suites have in common."""

from collections.abc import Mapping, Sequence
from typing import TypeVar

from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import Meta, Tokens
from shiftproof.scoring.repairs import Repairs
from shiftproof.scoring.settings import Settings
from shiftproof.scoring.summary import Rate
from shiftproof.scoring.usage import Cost, PassingCase, Usage
from shiftproof.wording import counted, on_one_line

FAILED_CASES_SHOWN = 5
WIDE_BELOW = 10

# Names of groups and of failures come from enums whose members are text.
NameT = TypeVar("NameT", bound=str)


def percent(share: float | None) -> str:
    return "n/a" if share is None else f"{share:.0%}"


def with_interval(rate: Rate | None) -> str:
    if rate is None:
        return "n/a"
    return f"{percent(rate.rate)} ({100 * rate.low:.0f}-{100 * rate.high:.0f})"


def with_count(rate: Rate | None) -> str:
    counts = f", {rate.count} of {rate.attempts}" if rate else ""
    return f"{with_interval(rate)}{counts}"


def _attempts_lines(most: int | None) -> list[str]:
    if most is None:
        return []
    return [f"up to {counted(most, 'attempt', 'attempts')} for each case"]


def _settings_lines(settings: Settings, even_if_none: bool) -> list[str]:
    words = settings.words()
    if not words and not even_if_none:
        return []
    return [f"settings: {', '.join(words) or 'none set'}"]


def _connections_lines(most: int | None) -> list[str]:
    return [] if most is None else [f"requests at once: at most {most}"]


def origin_lines(meta: Meta | None, even_without_settings: bool = False) -> list[str]:
    if meta is None:
        return []
    epochs = counted(meta.epochs, "epoch", "epochs")
    cases = counted(meta.cases, "case", "cases")
    return [
        f"model: {on_one_line(meta.model)}",
        f"prompt {on_one_line(meta.prompt_version)}, rules {meta.rules}, "
        f"{epochs} of {cases}",
        *_attempts_lines(meta.most_attempts()),
        *_settings_lines(meta.settings, even_without_settings),
        *_connections_lines(meta.max_connections),
    ]


def not_asked_lines(cases_not_asked: int) -> list[str]:
    if not cases_not_asked:
        return []
    others = counted(cases_not_asked, "case", "cases")
    return [f"not asked and not scored: {others} of the key"]


def heading_lines(cases_scored: int, runs: Sequence[str]) -> list[str]:
    cases = counted(cases_scored, "case", "cases")
    if len(runs) == 1:
        return [f"{cases}, 1 run, with 95% intervals"]
    return [
        f"{cases}, {len(runs)} runs",
        *(f"run {number}: {run}" for number, run in enumerate(runs, start=1)),
        "",
        f"all runs together, with 95% intervals for {cases}",
    ]


def pass_hat_k_lines(chances: Sequence[float]) -> list[str]:
    if len(chances) == 1:
        return []
    numbered = enumerate(chances, start=1)
    return [", ".join(f"pass^{k} {percent(chance)}" for k, chance in numbered)]


def _group_line(name: str, rate: Rate) -> str:
    note = ", so the interval is wide" if rate.cases < WIDE_BELOW else ""
    return f"  {name:<11}  {with_interval(rate)}, n is {rate.cases}{note}"


def group_lines(title: str, rates: Mapping[NameT, Rate]) -> list[str]:
    return [title, *(_group_line(name, rate) for name, rate in rates.items())]


def repair_lines(repairs: Repairs, final: Rate) -> list[str]:
    first = repairs.passed_first
    failed_first = first.attempts - first.count
    return [
        f"passed on the first attempt: {with_count(first)}",
        f"passed on the final attempt: {with_count(final)}",
        f"repaired: {repairs.repaired} of the {failed_first} that failed at first",
        f"mean number of attempts: {repairs.mean_attempts:.1f}",
    ]


def failure_line(failures: Mapping[NameT, int]) -> str:
    kinds = (f"{count} {kind}" for kind, count in failures.items() if count)
    return f"failures: {', '.join(kinds) or 'none'}"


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


def usage_lines(usage: Usage | None) -> list[str]:
    if usage is None:
        return []
    runs = enumerate(usage.runs, start=1)
    return [
        *(f"tokens in run {number}: {_in_and_out(run)}" for number, run in runs),
        *_passing_case_lines(usage.passing_case),
    ]


def attempt_lines(attempts: Sequence[str]) -> list[str]:
    # The mark keeps a reply from passing for a line of this report.
    return [
        line
        for number, text in enumerate(attempts, start=1)
        for line in (
            f"  attempt {number} of {len(attempts)}:",
            *(f"    | {written}" for written in text.splitlines() or [""]),
        )
    ]


def failed_lines(failed: Sequence[Sequence[str]]) -> list[str]:
    """Takes the lines of every failed case and shows the first few cases."""
    if not failed:
        return []
    shown = failed[:FAILED_CASES_SHOWN]
    return [
        "",
        f"{len(shown)} of {counted(len(failed), 'failed case', 'failed cases')}",
        *(line for lines in shown for line in lines),
    ]


def unknown_lines(unknown_cases: int) -> list[str]:
    if not unknown_cases:
        return []
    entries = counted(unknown_cases, "answer", "answers")
    return ["", f"not scored: {entries} to a case that is not in the key"]


def table_row(name: str, *rates: str, name_width: int = 14) -> str:
    cells = "".join(f"{rate:<17}" for rate in rates)
    return f"{name:<{name_width}}{cells}".rstrip()


def render_as_json(report: FrozenModel) -> str:
    return report.model_dump_json(indent=2) + "\n"

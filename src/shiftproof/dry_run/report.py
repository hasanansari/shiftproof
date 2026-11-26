"""Turns the forecast of a run into text."""

from collections.abc import Sequence

from shiftproof.dry_run.estimate import CHARACTERS_PER_TOKEN
from shiftproof.dry_run.forecast import Forecast, Outcome, PlannedRun, TextSize
from shiftproof.report_lines import origin_lines
from shiftproof.scoring.usage import Prices
from shiftproof.wording import counted

NAME_WIDTH = 30


def _row(name: str, cells: Sequence[str]) -> str:
    return f"{name:<{NAME_WIDTH}}{''.join(f'{cell:>13}' for cell in cells)}"


def _run_lines(run: PlannedRun) -> list[str]:
    cases = counted(run.meta.cases, "case", "cases")
    epochs = counted(run.meta.epochs, "epoch", "epochs")
    suite = f"Suite {run.suite.upper()}"
    no_repairs = [] if run.meta.most_attempts() else [f"{suite} has no repairs"]
    return [
        f"dry run of {suite}, no model was asked",
        *origin_lines(run.meta),
        *no_repairs,
        f"calls for first attempts: {run.conversations():,}, {cases} x {epochs}",
    ]


def _size_row(name: str, size: TextSize) -> str:
    return _row(name, [f"{size.characters:,}", f"{size.tokens:,}"])


def _first_attempt_lines(forecast: Forecast) -> list[str]:
    first = forecast.first_attempts
    return [
        "",
        _row("prompt of a first attempt", ["characters", "tokens"]),
        _size_row("shortest", first.shortest),
        _size_row("median", first.median),
        _size_row("longest", first.longest),
        _size_row("all calls", first.all_calls),
        "",
        f"tokens: an estimate, characters / {CHARACTERS_PER_TOKEN}, that can be off by "
        "a quarter in either direction and is not the count of any provider",
    ]


def _outcomes(forecast: Forecast) -> list[tuple[str, Outcome]]:
    once, repaired = forecast.one_attempt_each, forecast.every_attempt_used
    if repaired is None:
        return [("one attempt for each case", once)]
    return [
        ("every case passes at once", once),
        ("every case uses every attempt", repaired),
    ]


def _outcome_row(name: str, outcome: Outcome) -> str:
    cost = [] if outcome.cost is None else [f"{outcome.cost:,.4f}"]
    tokens = outcome.tokens
    counts = (outcome.calls, tokens.input, tokens.output)
    return _row(name, [*(f"{count:,}" for count in counts), *cost])


def _outcome_lines(forecast: Forecast) -> list[str]:
    cost = ["cost"] if forecast.prices else []
    return [
        "",
        _row("the whole run", ["calls", "tokens in", "tokens out", *cost]),
        *(_outcome_row(name, outcome) for name, outcome in _outcomes(forecast)),
    ]


def _guess_lines(forecast: Forecast) -> list[str]:
    guesses = forecast.guesses
    answer = f"a guess: {guesses.answer:,} tokens in an answer (--assume-answer-tokens)"
    if forecast.every_attempt_used is None:
        return [answer]
    return [
        "each later attempt sends the whole conversation again",
        answer,
        f"a guess: {guesses.feedback:,} tokens in the feedback to an answer "
        "(--assume-feedback-tokens)",
    ]


def _price_lines(prices: Prices | None) -> list[str]:
    if prices is None:
        return []
    return [
        f"cost at your prices: {prices.input:g} in and {prices.output:g} out per "
        "million tokens"
    ]


def render_forecast(forecast: Forecast) -> str:
    lines = [
        *_run_lines(forecast.run),
        *_first_attempt_lines(forecast),
        *_outcome_lines(forecast),
        "",
        *_guess_lines(forecast),
        "not included: a model that reasons before it answers can use many times more "
        "tokens out",
        *_price_lines(forecast.prices),
    ]
    return "\n".join(lines) + "\n"

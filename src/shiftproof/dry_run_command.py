"""What the run commands of all suites share: a dry run, and how it is told apart."""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

import typer

from shiftproof.case_set import Suite
from shiftproof.command_io import prices_from, refuse
from shiftproof.command_options import DryRunOptions, RunOptions
from shiftproof.dry_run.forecast import Guesses, PlannedRun, forecast
from shiftproof.dry_run.report import render_forecast
from shiftproof.scoring.attempts import MetaWithAttempts
from shiftproof.wording import on_one_line

_PROVIDER_AND_NAME = re.compile(r"[^/\s]+/\S+")


class FirstMessages(NamedTuple):
    suite: Suite
    prompt_version: str
    # One for each case that would be asked, in the order of the run.
    texts: Sequence[str]


def _require_model_name(model: str) -> None:
    # Whether it exists is for the provider to say, and nobody is contacted here.
    if not _PROVIDER_AND_NAME.fullmatch(model):
        name = on_one_line(model)
        refuse(f"--model has to look like provider/name, and it is {name!r}")


def _guesses_from(given: DryRunOptions, max_tokens: int | None) -> Guesses:
    usual = Guesses()
    answer = given.answer_tokens or usual.answer
    return Guesses(
        answer=min(answer, max_tokens or answer),
        feedback=given.feedback_tokens or usual.feedback,
    )


def print_dry_run(
    first: FirstMessages,
    options: RunOptions,
    given: DryRunOptions,
    attempts: int | None = None,
) -> None:
    """Without a number of attempts the suite is one in which nothing is repaired."""
    _require_model_name(options.model)
    prices = prices_from(given.price_in, given.price_out)
    meta = MetaWithAttempts(
        model=options.model,
        prompt_version=first.prompt_version,
        rules=options.rules,
        epochs=options.epochs,
        cases=len(first.texts),
        settings=options.settings,
        max_connections=options.max_connections,
        attempts=attempts,
    )
    planned = PlannedRun(first.suite, meta, first.texts)
    guesses = _guesses_from(given, options.settings.max_tokens)
    typer.echo(render_forecast(forecast(planned, guesses, prices)), nl=False)


def directory_for_answers(out: Path | None, given: DryRunOptions) -> Path:
    """Refuses a real run without a directory, or with options that it would ignore."""
    if any(option is not None for option in given):
        refuse("--price-in, --price-out and the --assume options need --dry-run")
    if out is None:
        refuse("--out is needed, except with --dry-run")
    return out

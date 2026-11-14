"""Calls the model through Inspect, and afterwards adds the scores to the log."""

import sys
from collections.abc import Sequence
from contextlib import redirect_stdout
from pathlib import Path

from inspect_ai import Task, eval, score
from inspect_ai.log import EvalLog, write_eval_log
from inspect_ai.model import Model, get_model
from rich.text import Text

from shiftproof.cases.key import KeyEntry
from shiftproof.runner.scorer import exact_match
from shiftproof.scoring.answers import NoAnswersError


def _in_plain_text(error: Exception) -> str:
    # Inspect marks up some of its messages for the terminal, as in [bold].
    return Text.from_markup(str(error)).plain


def _open(model: str | Model) -> Model:
    try:
        return get_model(model)
    except Exception as error:
        # For a missing key or package Inspect raises a type that it does not export.
        # Nothing but the model is opened here, so any error is about that model.
        raise NoAnswersError(_in_plain_text(error)) from error


def ask(task: Task, model: str | Model, epochs: int, log_directory: Path) -> EvalLog:
    opened = _open(model)
    try:
        # Inspect prints its progress, and stdout is for the report.
        with redirect_stdout(sys.stderr):
            (log,) = eval(
                task,
                model=opened,
                epochs=epochs,
                log_dir=str(log_directory),
                display="plain",
                score=False,
                # The raw requests repeat the messages and add the provider's headers.
                log_model_api=False,
            )
    except (ValueError, OSError) as error:
        raise NoAnswersError(_in_plain_text(error)) from error
    return log


def add_scores(log: EvalLog, key: Sequence[KeyEntry]) -> None:
    """Makes `inspect view` show the passes and failures of the report."""
    with redirect_stdout(sys.stderr):
        # Scoring takes no model, and naming none makes sure that it cannot call one.
        scored = score(log, exact_match(key), model="none", display="none")
        write_eval_log(scored)

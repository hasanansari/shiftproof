"""Calls the model through Inspect, and afterwards adds the scores to the log."""

import sys
from collections.abc import Sequence
from contextlib import redirect_stdout
from pathlib import Path
from typing import TypeVar

from inspect_ai import Task, eval, score
from inspect_ai._util.error import PrerequisiteError
from inspect_ai.log import EvalLog, write_eval_log
from inspect_ai.model import Model
from rich.text import Text

from shiftproof.cases.key import KeyEntry
from shiftproof.runner.scorer import exact_match
from shiftproof.scoring.answers import NoAnswersError

ModelT = TypeVar("ModelT", str, Model)


def _in_plain_text(error: Exception) -> str:
    # Inspect marks up some of its messages for the terminal, as in [bold].
    message = error.message if isinstance(error, PrerequisiteError) else error
    return Text.from_markup(str(message)).plain


def ask(task: Task, model: ModelT, epochs: int, log_directory: Path) -> EvalLog:
    try:
        # Inspect prints its progress, and stdout is for the report.
        with redirect_stdout(sys.stderr):
            (log,) = eval(
                task,
                # In a list, because a string with commas would become several models.
                model=[model],
                epochs=epochs,
                log_dir=str(log_directory),
                display="plain",
                score=False,
                # The raw requests repeat the messages and add the provider's headers.
                log_model_api=False,
            )
    except (PrerequisiteError, ValueError, OSError) as error:
        raise NoAnswersError(_in_plain_text(error)) from error
    return log


def add_scores(log: EvalLog, key: Sequence[KeyEntry]) -> None:
    """Makes `inspect view` show the passes and failures of the report."""
    with redirect_stdout(sys.stderr):
        # Scoring takes no model, and naming none makes sure that it cannot call one.
        scored = score(log, exact_match(key), model="none", display="none")
        write_eval_log(scored)

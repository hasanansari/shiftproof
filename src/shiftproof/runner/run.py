"""Calls the model through Inspect, and afterwards adds the scores to the log."""

import sys
from collections.abc import Callable
from contextlib import redirect_stdout
from pathlib import Path

from inspect_ai import Task, eval, score, task_with
from inspect_ai.log import EvalLog, write_eval_log
from inspect_ai.model import Model, get_model
from inspect_ai.scorer import Scorer
from rich.text import Text

from shiftproof.command_io import write
from shiftproof.runner.export import render_answers
from shiftproof.runner.generation import config_for
from shiftproof.scoring.answers import AnswersFile, NoAnswersError
from shiftproof.scoring.settings import Settings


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


def with_settings(task: Task, settings: Settings, max_connections: int | None) -> Task:
    """Every attempt at a case is asked with all of them."""
    return task_with(task, config=config_for(settings, max_connections))


def ask(task: Task, model: str | Model, epochs: int, log_directory: Path) -> EvalLog:
    opened = _open(model)
    try:
        # Inspect prints its progress, and stdout is for the report.
        with redirect_stdout(sys.stderr):
            logs = eval(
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
    if not logs:
        # After Ctrl-C Inspect finishes the log and returns none.
        raise NoAnswersError(
            f"the run was stopped before it finished\nits log is in {log_directory}"
        )
    return logs[0]


def write_answers(
    task: Task,
    model: str,
    epochs: int,
    out: Path,
    export: Callable[[Path], AnswersFile],
) -> EvalLog:
    """Asks the model, and puts its answers next to the log that they come from."""
    log = ask(task, model, epochs, out / "logs")
    write(render_answers(export(Path(log.location))), out / "answers.json")
    return log


def add_scores(log: EvalLog, scorer: Scorer) -> None:
    """Makes `inspect view` show the passes and failures of the report."""
    with redirect_stdout(sys.stderr):
        # Scoring takes no model, and naming none makes sure that it cannot call one.
        scored = score(log, scorer, model="none", display="none")
        write_eval_log(scored)

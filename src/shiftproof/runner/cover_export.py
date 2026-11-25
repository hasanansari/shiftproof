"""Turns the log of a run of Suite B into its answers file."""

from collections.abc import Sequence
from pathlib import Path

from inspect_ai.log import EvalSample

from shiftproof.runner.cover_task import TASK_NAME
from shiftproof.runner.export import (
    finished_log,
    meta_of,
    samples_by_epoch,
    tokens_in,
)
from shiftproof.scoring.attempts import (
    AttemptsFile,
    MetaWithAttempts,
    RunWithAttempts,
)
from shiftproof.scoring.completion import object_or_text


def _replies(sample: EvalSample) -> tuple[str, ...]:
    return tuple(each.text for each in sample.messages if each.role == "assistant")


def _run(samples: Sequence[EvalSample]) -> RunWithAttempts:
    attempts = {str(sample.id): _replies(sample) for sample in samples}
    return RunWithAttempts(
        # Inspect adds up all the calls for a sample, so failed attempts count as well.
        tokens=tokens_in(samples),
        cases={name: object_or_text(replies[-1]) for name, replies in attempts.items()},
        attempts=attempts,
    )


def export_cover_log(log_file: Path) -> AttemptsFile:
    """One run for each epoch."""
    log = finished_log(log_file, TASK_NAME)
    runs = tuple(map(_run, samples_by_epoch(log)))
    return AttemptsFile(meta=meta_of(log, runs, MetaWithAttempts), runs=runs)

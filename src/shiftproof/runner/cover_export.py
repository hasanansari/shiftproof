"""Turns the log of a run of Suite B into its answers file."""

from collections.abc import Sequence
from pathlib import Path

from inspect_ai.log import EvalSample

from shiftproof.cover.answers import CoverAnswersFile, CoverMeta, CoverRunInFile
from shiftproof.runner.cover_task import TASK_NAME
from shiftproof.runner.export import (
    entry_of,
    finished_log,
    meta_of,
    samples_by_epoch,
    tokens_in,
)


def _replies(sample: EvalSample) -> tuple[str, ...]:
    return tuple(each.text for each in sample.messages if each.role == "assistant")


def _run(samples: Sequence[EvalSample]) -> CoverRunInFile:
    attempts = {str(sample.id): _replies(sample) for sample in samples}
    return CoverRunInFile(
        # Inspect adds up all the calls for a sample, so failed attempts count as well.
        tokens=tokens_in(samples),
        cases={name: entry_of(replies[-1]) for name, replies in attempts.items()},
        attempts=attempts,
    )


def export_cover_log(log_file: Path) -> CoverAnswersFile:
    """One run for each epoch."""
    log = finished_log(log_file, TASK_NAME)
    runs = tuple(map(_run, samples_by_epoch(log)))
    return CoverAnswersFile(meta=meta_of(log, runs, CoverMeta), runs=runs)

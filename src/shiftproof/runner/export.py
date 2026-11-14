"""Turns an Inspect log into the answers file."""

from collections.abc import Sequence
from itertools import chain, groupby
from pathlib import Path
from typing import TypeVar

from inspect_ai.log import EvalLog, EvalSample, read_eval_log
from inspect_ai.model import ModelUsage
from pydantic import ValidationError

from shiftproof.runner.task import TASK_NAME
from shiftproof.scoring.answers import (
    AnswersFile,
    Meta,
    NoAnswersError,
    RunInFile,
    Tokens,
)
from shiftproof.scoring.completion import object_in
from shiftproof.scoring.usage import total_of
from shiftproof.wording import describe_invalid

MetaT = TypeVar("MetaT", bound=Meta)


def _read_log(log_file: Path) -> EvalLog:
    try:
        return read_eval_log(log_file, resolve_attachments=True)
    except OSError as error:
        raise NoAnswersError(f"cannot read {log_file}: {error.strerror}") from error
    except ValueError as error:
        raise NoAnswersError(f"{log_file} is not an Inspect log") from error


def finished_log(log_file: Path, task: str) -> EvalLog:
    log = _read_log(log_file)
    if log.eval.task != task:
        raise NoAnswersError(f"{log_file} is a log of {log.eval.task}, not of {task}")
    if log.status != "success":
        # Its missing answers would count against the model.
        reason = log.error.message if log.error else log.status
        raise NoAnswersError(f"the run did not finish: {reason}\nits log is {log_file}")
    return log


def entry_of(completion: str) -> object:
    try:
        return object_in(completion)
    except ValueError:
        # Kept as text, which the reader of the file turns into "no answer" and why.
        return completion


def _tokens_of(usage: ModelUsage) -> Tokens:
    # Inspect counts the tokens that went through a cache apart from the others.
    read, written = usage.input_tokens_cache_read, usage.input_tokens_cache_write
    return Tokens(
        input=usage.input_tokens + (read or 0) + (written or 0),
        output=usage.output_tokens,
    )


def tokens_in(samples: Sequence[EvalSample]) -> Tokens | None:
    # A local server may not count tokens, and then there is no total to give.
    if not all(sample.model_usage for sample in samples):
        return None
    usages = chain.from_iterable(sample.model_usage.values() for sample in samples)
    return total_of([_tokens_of(usage) for usage in usages])


def samples_by_epoch(log: EvalLog) -> list[list[EvalSample]]:
    in_order = sorted(
        log.samples or [], key=lambda sample: (sample.epoch, str(sample.id))
    )
    by_epoch = groupby(in_order, key=lambda sample: sample.epoch)
    return [list(samples) for _, samples in by_epoch]


def meta_of(log: EvalLog, runs: Sequence[RunInFile], shape: type[MetaT]) -> MetaT:
    counts = {"epochs": len(runs), "cases": len(runs[0].cases)}
    try:
        # The task put the rest into the metadata when it was asked.
        return shape.model_validate({"model": log.eval.model} | counts | log.metadata)
    except ValidationError as error:
        raise NoAnswersError(
            f"{log.location} is not the log of a shiftproof run\n"
            f"{describe_invalid(error)}"
        ) from error


def _run(samples: Sequence[EvalSample]) -> RunInFile:
    entries = {str(each.id): entry_of(each.output.completion) for each in samples}
    return RunInFile(tokens=tokens_in(samples), cases=entries)


def export_log(log_file: Path) -> AnswersFile:
    """One run for each epoch."""
    log = finished_log(log_file, TASK_NAME)
    runs = tuple(map(_run, samples_by_epoch(log)))
    return AnswersFile(meta=meta_of(log, runs, Meta), runs=runs)


def render_answers(file: AnswersFile) -> str:
    return file.model_dump_json(indent=2) + "\n"

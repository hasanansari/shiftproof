"""Turns an Inspect log into the answers file. Nothing else reads these logs."""

from collections.abc import Sequence
from itertools import chain, groupby
from pathlib import Path

from inspect_ai.log import EvalLog, EvalSample, read_eval_log
from inspect_ai.model import ModelUsage
from pydantic import ValidationError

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


def _finished_log(log_file: Path) -> EvalLog:
    try:
        log = read_eval_log(log_file, resolve_attachments=True)
    except OSError as error:
        raise NoAnswersError(f"cannot read {log_file}: {error.strerror}") from error
    except ValueError as error:
        raise NoAnswersError(f"{log_file} is not an Inspect log") from error
    if log.status != "success":
        # Its missing answers would count against the model.
        reason = log.error.message if log.error else log.status
        raise NoAnswersError(f"the run did not finish: {reason}\nits log is {log_file}")
    return log


def _entry(completion: str) -> object:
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


def _tokens(samples: Sequence[EvalSample]) -> Tokens | None:
    # A local server may not count tokens, and then there is no total to give.
    if not all(sample.model_usage for sample in samples):
        return None
    usages = chain.from_iterable(sample.model_usage.values() for sample in samples)
    return total_of([_tokens_of(usage) for usage in usages])


def _run(samples: Sequence[EvalSample]) -> RunInFile:
    entries = {str(sample.id): _entry(sample.output.completion) for sample in samples}
    return RunInFile(tokens=_tokens(samples), cases=entries)


def _runs(samples: Sequence[EvalSample]) -> tuple[RunInFile, ...]:
    in_order = sorted(samples, key=lambda sample: (sample.epoch, str(sample.id)))
    by_epoch = groupby(in_order, key=lambda sample: sample.epoch)
    return tuple(_run(list(epoch)) for _, epoch in by_epoch)


def _meta(log: EvalLog, runs: Sequence[RunInFile]) -> Meta:
    return Meta.model_validate(
        {
            "model": log.eval.model,
            "prompt_version": log.metadata.get("prompt_version"),
            "rules": log.metadata.get("rules"),
            "epochs": len(runs),
            "cases": len(runs[0].cases),
        }
    )


def export_log(log_file: Path) -> AnswersFile:
    """One run for each epoch."""
    log = _finished_log(log_file)
    runs = _runs(log.samples or [])
    try:
        return AnswersFile(meta=_meta(log, runs), runs=runs)
    except ValidationError as error:
        raise NoAnswersError(
            f"{log_file} is not the log of a shiftproof run\n{describe_invalid(error)}"
        ) from error


def render_answers(file: AnswersFile) -> str:
    return file.model_dump_json(indent=2) + "\n"

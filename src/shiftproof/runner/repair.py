"""The loop in which a model repairs its answers, for every suite that has one."""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from inspect_ai.log import EvalSample
from inspect_ai.model import ChatMessageUser
from inspect_ai.solver import Generate, Solver, TaskState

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

# Takes the metadata of a sample and a reply. Returns the next message, or nothing if
# the case is over.
Feedback = Callable[[Mapping[str, object], str], str | None]


def asking_again(attempts: int, feedback: Feedback) -> Solver:
    """Asks until there is no more to say about an answer, or it was the last one."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        for _ in range(attempts - 1):
            state = await generate(state)
            message = feedback(state.metadata, state.output.completion)
            if message is None:
                return state
            state.messages.append(ChatMessageUser(content=message))
        return await generate(state)

    return solve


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


def export_attempts(log_file: Path, task: str) -> AttemptsFile:
    """One run for each epoch."""
    log = finished_log(log_file, task)
    runs = tuple(map(_run, samples_by_epoch(log)))
    return AttemptsFile(meta=meta_of(log, runs, MetaWithAttempts), runs=runs)

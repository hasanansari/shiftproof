"""Answers files of an agent that is told what is wrong and may try again.

Its last attempt at a case is its answer, and the earlier ones are kept next to it.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Annotated, Generic, NamedTuple, Self, TypeVar

from pydantic import Field, PositiveInt, model_validator

from shiftproof.scoring.answers import (
    AnswersFile,
    Meta,
    RunInFile,
    Tokens,
    predictions_in,
)
from shiftproof.scoring.completion import object_or_text

AnswerT = TypeVar("AnswerT")

# Every reply as the agent wrote it, in order.
Attempts = Annotated[tuple[str, ...], Field(min_length=1)]
AttemptsInRun = Mapping[str, Attempts]


class MetaWithAttempts(Meta):
    # The most that a case could have.
    attempts: PositiveInt | None = None

    def most_attempts(self) -> int | None:
        return self.attempts


def _as_json(entry: object) -> str:
    # Python takes true for 1, and a reader of answers does not.
    document = object_or_text(entry) if isinstance(entry, str) else entry
    return json.dumps(document, sort_keys=True)


class RunWithAttempts(RunInFile):
    attempts: dict[str, Attempts] | None = None

    @model_validator(mode="after")
    def _require_the_last_attempts_to_be_the_answers(self) -> Self:
        if self.attempts is None:
            return self
        answers = {name: _as_json(entry) for name, entry in self.cases.items()}
        last = {name: _as_json(each[-1]) for name, each in self.attempts.items()}
        if last != answers:
            raise ValueError("the last attempts are not the answers in cases")
        return self


class AttemptsFile(AnswersFile):
    meta: MetaWithAttempts | None = None
    runs: tuple[RunWithAttempts, ...] = Field(min_length=1)


class AttemptedPredictions(NamedTuple, Generic[AnswerT]):
    """The final answers. Attempts are missing if any run of the file has none."""

    runs: Sequence[Mapping[str, AnswerT]]
    meta: MetaWithAttempts | None = None
    tokens: Sequence[Tokens] | None = None
    attempts: Sequence[AttemptsInRun] | None = None


def read_attempts(
    document: bytes, read: Callable[[object], AnswerT]
) -> AttemptedPredictions[AnswerT]:
    file = AttemptsFile.model_validate_json(document)
    final = predictions_in(file, read)
    recorded = [run.attempts for run in file.runs if run.attempts is not None]
    return AttemptedPredictions(
        runs=final.runs,
        meta=file.meta,
        tokens=final.tokens,
        attempts=recorded if len(recorded) == len(file.runs) else None,
    )


def at_first(
    final: AttemptedPredictions[AnswerT], read: Callable[[object], AnswerT]
) -> AttemptedPredictions[AnswerT] | None:
    """The same runs with the first answer to each case, if that was recorded."""
    if final.attempts is None:
        return None
    first = [
        {case_id: read(tried[0]) for case_id, tried in run.items()}
        for run in final.attempts
    ]
    return final._replace(runs=first)

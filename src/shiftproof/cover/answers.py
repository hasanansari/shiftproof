"""Reads who should take the open shift, in the same kind of file as Suite A.

An agent that is told what is wrong may try again, and its last attempt is its answer.
"""

from collections.abc import Mapping, Sequence
from typing import Annotated, NamedTuple, Self

from pydantic import Field, PositiveInt, model_validator

from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import (
    AnswersFile,
    Meta,
    NoAnswer,
    RunInFile,
    Tokens,
    predictions_in,
    read_entry,
)

# Every reply as the agent wrote it, in order.
Attempts = Annotated[tuple[str, ...], Field(min_length=1)]


class Cover(FrozenModel):
    employee_id: str
    # Strict, or a break of "30" or true would count as a number.
    unpaid_break_minutes: int = Field(strict=True, ge=0, le=LONGEST_BREAK)


class Decision(FrozenModel):
    """No cover means that nobody can take the shift lawfully."""

    cover: Cover | None
    explanation: str | None = None


CoverAnswer = Decision | NoAnswer
CoverRun = Mapping[str, CoverAnswer]
AttemptsInRun = Mapping[str, Attempts]


def read_decision(entry: object) -> CoverAnswer:
    return read_entry(entry, Decision)


class CoverMeta(Meta):
    # The most that a case could have.
    attempts: PositiveInt | None = None

    def most_attempts(self) -> int | None:
        return self.attempts


class CoverRunInFile(RunInFile):
    attempts: dict[str, Attempts] | None = None

    @model_validator(mode="after")
    def _require_the_last_attempts_to_be_the_answers(self) -> Self:
        if self.attempts is None:
            return self
        answers = {name: read_decision(entry) for name, entry in self.cases.items()}
        last = {name: read_decision(each[-1]) for name, each in self.attempts.items()}
        if last != answers:
            raise ValueError("the last attempts are not the answers in cases")
        return self


class CoverAnswersFile(AnswersFile):
    meta: CoverMeta | None = None
    runs: tuple[CoverRunInFile, ...] = Field(min_length=1)


class CoverPredictions(NamedTuple):
    """The final answers. Attempts are missing if any run of the file has none."""

    runs: Sequence[CoverRun]
    meta: CoverMeta | None = None
    tokens: Sequence[Tokens] | None = None
    attempts: Sequence[AttemptsInRun] | None = None


def first_answers(attempts: Sequence[AttemptsInRun]) -> list[CoverRun]:
    return [
        {case_id: read_decision(tried[0]) for case_id, tried in run.items()}
        for run in attempts
    ]


def read_decisions(document: bytes) -> CoverPredictions:
    file = CoverAnswersFile.model_validate_json(document)
    final = predictions_in(file, read_decision)
    recorded = [run.attempts for run in file.runs if run.attempts is not None]
    return CoverPredictions(
        runs=final.runs,
        meta=file.meta,
        tokens=final.tokens,
        attempts=recorded if len(recorded) == len(file.runs) else None,
    )

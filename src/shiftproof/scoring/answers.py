"""Reads what an agent says about each case.

A model often returns something malformed, and that must cost it one case and never the
run. Only the frame around the cases has to be right. Every suite has that frame, and
reads its own kind of entry inside it.
"""

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from enum import StrEnum
from typing import Annotated, Generic, NamedTuple, Self, TypeVar

from pydantic import (
    AfterValidator,
    Field,
    NonNegativeInt,
    PositiveInt,
    ValidationError,
    model_validator,
)

from shiftproof.case_set import Fingerprint
from shiftproof.model import FrozenModel
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.scoring.completion import object_in
from shiftproof.scoring.settings import Settings
from shiftproof.wording import describe_invalid

ShapeT = TypeVar("ShapeT", bound=FrozenModel)
AnswerT = TypeVar("AnswerT")


def _require_registered(rule_id: str) -> str:
    known = registered_rule_ids()
    if rule_id not in known:
        raise ValueError(f"unknown rule {rule_id!r}, expected one of {list(known)}")
    return rule_id


class Place(NamedTuple):
    rule_id: str
    employee_id: str
    business_date: date


class Claim(FrozenModel):
    rule_id: Annotated[str, AfterValidator(_require_registered)]
    employee_id: str
    business_date: date
    explanation: str | None = None

    def place(self) -> Place:
        return Place(self.rule_id, self.employee_id, self.business_date)


def _without_repeats(claims: tuple[Claim, ...]) -> tuple[Claim, ...]:
    first: dict[Place, Claim] = {}
    for claim in claims:
        first.setdefault(claim.place(), claim)
    return tuple(first.values())


class Claims(FrozenModel):
    claims: Annotated[tuple[Claim, ...], AfterValidator(_without_repeats)]


class NoAnswer(FrozenModel):
    reason: str


Answer = Claims | NoAnswer
Run = Mapping[str, Answer]


class NoAnswersError(Exception):
    """A run or its log gives nothing that could be scored."""


class RulesMode(StrEnum):
    """Whether the task text gave the numbers of the rules or only their names."""

    GIVEN = "given"
    UNSPECIFIED = "unspecified"


class Tokens(FrozenModel):
    input: NonNegativeInt
    output: NonNegativeInt


class RunInFile(FrozenModel):
    tokens: Tokens | None = None
    cases: dict[str, object]


class Meta(FrozenModel):
    """Where the answers come from. The first cases in id order were asked."""

    model: str
    prompt_version: str
    rules: RulesMode
    epochs: PositiveInt
    cases: PositiveInt
    settings: Settings = Settings()
    # The most requests that could be open at once. A model never sees this number, so
    # it is no setting.
    max_connections: PositiveInt | None = None
    # The fingerprint of the case files. Files from before it existed have none.
    set: Fingerprint | None = None

    def fits(self, runs: Sequence[RunInFile]) -> bool:
        most_answers = max(len(run.cases) for run in runs)
        return self.epochs == len(runs) and self.cases >= most_answers

    def most_attempts(self) -> int | None:
        """How often an agent could answer a case, in a suite that lets it repair."""
        return None


class AnswersFile(FrozenModel):
    meta: Meta | None = None
    runs: tuple[RunInFile, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _require_meta_that_fits_the_runs(self) -> Self:
        # Only the cases that meta counts are scored, so a wrong count could hide some.
        if self.meta and not self.meta.fits(self.runs):
            raise ValueError("meta gives another number of epochs or cases than runs")
        return self


class Predictions(NamedTuple, Generic[AnswerT]):
    runs: Sequence[Mapping[str, AnswerT]]
    meta: Meta | None = None
    tokens: Sequence[Tokens] | None = None


def read_entry(entry: object, shape: type[ShapeT]) -> ShapeT | NoAnswer:
    """An entry is a JSON value, or the text of a whole completion."""
    try:
        document = object_in(entry) if isinstance(entry, str) else entry
        return shape.model_validate(document)
    except ValidationError as error:
        return NoAnswer(reason=describe_invalid(error))
    except ValueError as error:
        return NoAnswer(reason=str(error))


def read_answer(entry: object) -> Answer:
    return read_entry(entry, Claims)


def _tokens_of(runs: Sequence[RunInFile]) -> Sequence[Tokens] | None:
    counted = [run.tokens for run in runs if run.tokens]
    # A total over some of the runs would pass for the total of all of them.
    return counted if len(counted) == len(runs) else None


def predictions_in(
    file: AnswersFile, read: Callable[[object], AnswerT]
) -> Predictions[AnswerT]:
    answered = [
        {case_id: read(entry) for case_id, entry in run.cases.items()}
        for run in file.runs
    ]
    return Predictions(answered, file.meta, _tokens_of(file.runs))


def read_predictions(document: bytes) -> Predictions[Answer]:
    return predictions_in(AnswersFile.model_validate_json(document), read_answer)

"""Reads what an agent says about each rota.

A model often returns something malformed, and that must cost it one case and never the
run. Only the frame around the cases has to be right.
"""

from collections.abc import Mapping
from datetime import date
from typing import Annotated, NamedTuple

from pydantic import AfterValidator, Field, ValidationError

from shiftproof.model import FrozenModel
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.scoring.completion import object_in
from shiftproof.wording import describe_invalid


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


class _RunInFile(FrozenModel):
    cases: dict[str, object]


class _PredictionsFile(FrozenModel):
    runs: tuple[_RunInFile, ...] = Field(min_length=1)


def read_answer(entry: object) -> Answer:
    """An entry is a JSON value, or the text of a whole completion."""
    try:
        document = object_in(entry) if isinstance(entry, str) else entry
        return Claims.model_validate(document)
    except ValidationError as error:
        return NoAnswer(reason=describe_invalid(error))
    except ValueError as error:
        return NoAnswer(reason=str(error))


def read_predictions(document: bytes) -> tuple[Run, ...]:
    file = _PredictionsFile.model_validate_json(document)
    return tuple(
        {case_id: read_answer(entry) for case_id, entry in run.cases.items()}
        for run in file.runs
    )

"""Reads who should take the open shift, in the same kind of file as Suite A."""

from collections.abc import Mapping

from pydantic import Field

from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import NoAnswer, read_entry
from shiftproof.scoring.attempts import AttemptedPredictions, read_attempts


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


def read_decision(entry: object) -> CoverAnswer:
    return read_entry(entry, Decision)


CoverPredictions = AttemptedPredictions[CoverAnswer]


def read_decisions(document: bytes) -> CoverPredictions:
    return read_attempts(document, read_decision)

"""Reads who works which slot, in the same kind of file as the other suites."""

from collections.abc import Mapping

from shiftproof.model import FrozenModel
from shiftproof.roster.brief import Assignment
from shiftproof.scoring.answers import (
    AnswersFile,
    NoAnswer,
    Predictions,
    predictions_in,
    read_entry,
)


class Roster(FrozenModel):
    """One malformed assignment makes the whole answer unreadable (decision 191)."""

    assignments: tuple[Assignment, ...]
    explanation: str | None = None


RosterAnswer = Roster | NoAnswer
RosterRun = Mapping[str, RosterAnswer]


def read_roster(entry: object) -> RosterAnswer:
    return read_entry(entry, Roster)


def read_rosters(document: bytes) -> Predictions[RosterAnswer]:
    return predictions_in(AnswersFile.model_validate_json(document), read_roster)

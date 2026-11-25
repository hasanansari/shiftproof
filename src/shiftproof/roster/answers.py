"""Reads who works which slot, in the same kind of file as the other suites."""

from collections.abc import Mapping

from shiftproof.model import FrozenModel
from shiftproof.roster.brief import Assignment
from shiftproof.scoring.answers import NoAnswer, read_entry
from shiftproof.scoring.attempts import AttemptedPredictions, read_attempts


class Roster(FrozenModel):
    """One malformed assignment makes the whole answer unreadable (decision 191)."""

    assignments: tuple[Assignment, ...]
    explanation: str | None = None


RosterAnswer = Roster | NoAnswer
RosterRun = Mapping[str, RosterAnswer]


def read_roster(entry: object) -> RosterAnswer:
    return read_entry(entry, Roster)


RosterPredictions = AttemptedPredictions[RosterAnswer]


def read_rosters(document: bytes) -> RosterPredictions:
    return read_attempts(document, read_roster)

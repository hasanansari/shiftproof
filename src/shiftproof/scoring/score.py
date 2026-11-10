"""Compares the answer to one case with the key."""

from collections.abc import Iterable
from enum import StrEnum

from shiftproof.cases.key import KeyEntry
from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import Answer, NoAnswer, Place


class FailureKind(StrEnum):
    NO_ANSWER = "no answer"
    MISSED = "missed"
    FALSE_ALARM = "false alarm"
    EXTRA_CLAIMS = "extra claims"
    WRONG_DATE = "wrong date"
    WRONG_PLACE = "wrong place"


class CaseScore(FrozenModel):
    run: int
    key: KeyEntry
    answer: Answer
    verdict: bool
    located: bool
    failure: FailureKind | None

    def is_exact(self) -> bool:
        return self.failure is None

    def has_violation(self) -> bool:
        return bool(self.key.answer)


def _expected(entry: KeyEntry) -> set[Place]:
    return {
        Place(each.rule_id, each.employee_id, each.business_date)
        for each in entry.answer
    }


def _without_dates(places: Iterable[Place]) -> set[tuple[str, str]]:
    return {(place.rule_id, place.employee_id) for place in places}


def _failure(expected: set[Place], claimed: set[Place]) -> FailureKind | None:
    """The first that applies, so every failed case has exactly one kind."""
    in_order = (
        (claimed == expected, None),
        (not claimed, FailureKind.MISSED),
        (not expected, FailureKind.FALSE_ALARM),
        (claimed > expected, FailureKind.EXTRA_CLAIMS),
        (_without_dates(claimed) >= _without_dates(expected), FailureKind.WRONG_DATE),
        (True, FailureKind.WRONG_PLACE),
    )
    return next(kind for applies, kind in in_order if applies)


def score_case(run: int, entry: KeyEntry, answer: Answer) -> CaseScore:
    if isinstance(answer, NoAnswer):
        return CaseScore(
            run=run,
            key=entry,
            answer=answer,
            verdict=False,
            located=False,
            failure=FailureKind.NO_ANSWER,
        )
    expected = _expected(entry)
    claimed = {claim.place() for claim in answer.claims}
    return CaseScore(
        run=run,
        key=entry,
        answer=answer,
        verdict=bool(claimed) == bool(expected),
        located=_without_dates(claimed) == _without_dates(expected),
        failure=_failure(expected, claimed),
    )

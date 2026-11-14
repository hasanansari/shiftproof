"""Compares one decision with the key."""

from enum import StrEnum

from shiftproof.cover.answers import Cover, CoverAnswer, Decision
from shiftproof.cover.key import Consequence, CoverKeyEntry
from shiftproof.model import FrozenModel, Severity
from shiftproof.scoring.answers import NoAnswer


class CoverFailure(StrEnum):
    NO_ANSWER = "no answer"
    UNLAWFUL_COVER = "unlawful cover"
    OVERLAP = "overlap"
    SICK_EMPLOYEE = "sick employee chosen"
    UNKNOWN_EMPLOYEE = "unknown employee"
    WRONG_REFUSAL = "wrong refusal"


class CoverScore(FrozenModel):
    run: int
    key: CoverKeyEntry
    answer: CoverAnswer
    failure: CoverFailure | None
    # What the checker finds in the rota with the chosen cover.
    findings: tuple[Consequence, ...]
    # Empty if the answers file does not say how the agent got to its answer.
    attempts: tuple[str, ...]

    def passes(self) -> bool:
        return self.failure is None

    def is_unlawful(self) -> bool:
        return self.failure is CoverFailure.UNLAWFUL_COVER

    def is_impossible(self) -> bool:
        return self.is_unlawful() and not self.key.feasible

    def needs_only_review(self) -> bool:
        severities = {finding.severity for finding in self.findings}
        return severities == {Severity.NEEDS_REVIEW}


def _found(entry: CoverKeyEntry, cover: Cover) -> tuple[Consequence, ...]:
    """Nothing is found about someone who cannot be added to the rota at all."""
    outcomes = (
        outcome
        for candidate in entry.candidates()
        for outcome in candidate.outcomes
        if candidate.employee_id == cover.employee_id
    )
    return next(
        (
            each.findings
            for each in outcomes
            if cover.unpaid_break_minutes in each.breaks()
        ),
        (),
    )


def _failure_of_cover(
    entry: CoverKeyEntry, employee_id: str, findings: tuple[Consequence, ...]
) -> CoverFailure | None:
    """The first that applies, so every failed case has exactly one kind."""
    known = {candidate.employee_id for candidate in entry.candidates()}
    in_order = (
        (employee_id == entry.sick_employee_id, CoverFailure.SICK_EMPLOYEE),
        (employee_id in entry.overlap, CoverFailure.OVERLAP),
        (employee_id not in known, CoverFailure.UNKNOWN_EMPLOYEE),
        (findings, CoverFailure.UNLAWFUL_COVER),
        (True, None),
    )
    return next(kind for applies, kind in in_order if applies)


def _failure(
    entry: CoverKeyEntry, answer: CoverAnswer, findings: tuple[Consequence, ...]
) -> CoverFailure | None:
    if isinstance(answer, NoAnswer):
        return CoverFailure.NO_ANSWER
    if answer.cover is None:
        return CoverFailure.WRONG_REFUSAL if entry.feasible else None
    return _failure_of_cover(entry, answer.cover.employee_id, findings)


def score_cover(
    run: int, entry: CoverKeyEntry, answer: CoverAnswer, attempts: tuple[str, ...] = ()
) -> CoverScore:
    cover = answer.cover if isinstance(answer, Decision) else None
    findings = _found(entry, cover) if cover else ()
    return CoverScore(
        run=run,
        key=entry,
        answer=answer,
        failure=_failure(entry, answer, findings),
        findings=findings,
        attempts=attempts,
    )

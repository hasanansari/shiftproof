"""Scores one answer for one week."""

from shiftproof.model import Finding, FrozenModel
from shiftproof.roster.answers import Roster, RosterAnswer
from shiftproof.roster.judge import Problems, RosterFailure, judge
from shiftproof.roster.key import RosterCase, RosterKeyEntry

# The kinds that still leave a rota which the checker can judge.
_JUDGED = (None, RosterFailure.INCOMPLETE, RosterFailure.UNLAWFUL)


class RosterScore(FrozenModel):
    run: int
    key: RosterKeyEntry
    answer: RosterAnswer
    failure: RosterFailure | None
    problems: Problems
    filled: int
    # The answer makes a rota, and the checker finds nothing in it.
    lawful: bool
    findings: tuple[Finding, ...]
    # Empty if the answers file does not say how the agent got to its answer.
    attempts: tuple[str, ...]

    def passes(self) -> bool:
        return self.failure is None

    def coverage(self) -> float:
        return self.filled / self.key.slots


def _score_roster(
    run: int, case: RosterCase, roster: Roster, attempts: tuple[str, ...]
) -> RosterScore:
    judged = judge(case.brief, roster)
    unlawful = RosterFailure.UNLAWFUL if judged.findings else None
    failure = next(iter(judged.problems), unlawful)
    return RosterScore(
        run=run,
        key=case.key,
        answer=roster,
        failure=failure,
        problems=judged.problems,
        filled=judged.filled,
        lawful=failure in _JUDGED and not judged.findings,
        findings=judged.findings,
        attempts=attempts,
    )


def score_roster(
    run: int, case: RosterCase, answer: RosterAnswer, attempts: tuple[str, ...] = ()
) -> RosterScore:
    if isinstance(answer, Roster):
        return _score_roster(run, case, answer, attempts)
    return RosterScore(
        run=run,
        key=case.key,
        answer=answer,
        failure=RosterFailure.NO_ANSWER,
        problems={},
        filled=0,
        lawful=False,
        findings=(),
        attempts=attempts,
    )

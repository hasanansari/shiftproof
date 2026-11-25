"""Shows in Inspect what the scoring core says. It judges nothing itself."""

from collections.abc import Callable, Sequence

from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Score,
    Scorer,
    Target,
    accuracy,
    scorer,
)
from inspect_ai.solver import TaskState

from shiftproof.cases.key import KeyEntry
from shiftproof.cover.answers import read_decision
from shiftproof.cover.key import CoverKeyEntry
from shiftproof.cover.score import score_cover
from shiftproof.roster.answers import read_roster
from shiftproof.roster.key import RosterCase
from shiftproof.roster.score import score_roster
from shiftproof.scoring.answers import read_answer
from shiftproof.scoring.score import score_case


def _scorer_named(name: str, failure_of: Callable[[TaskState], str | None]) -> Scorer:
    async def judge(state: TaskState, target: Target) -> Score:
        failure = failure_of(state)
        return Score(
            value=INCORRECT if failure else CORRECT,
            answer=state.output.completion,
            metadata={"failure": failure},
        )

    # Inspect writes the arguments of a scorer into the log. This function has none,
    # which keeps the key out of it.
    def without_arguments() -> Scorer:
        return judge

    register = scorer(metrics=[accuracy()], name=name)
    registered: Scorer = register(without_arguments)()
    return registered


def exact_match(key: Sequence[KeyEntry]) -> Scorer:
    entries = {entry.id: entry for entry in key}

    def failure_of(state: TaskState) -> str | None:
        answer = read_answer(state.output.completion)
        return score_case(state.epoch, entries[str(state.sample_id)], answer).failure

    return _scorer_named("exact_match", failure_of)


def lawful_cover(key: Sequence[CoverKeyEntry]) -> Scorer:
    entries = {entry.id: entry for entry in key}

    def failure_of(state: TaskState) -> str | None:
        answer = read_decision(state.output.completion)
        return score_cover(state.epoch, entries[str(state.sample_id)], answer).failure

    return _scorer_named("lawful_cover", failure_of)


def lawful_roster(cases: Sequence[RosterCase]) -> Scorer:
    by_id = {case.id: case for case in cases}

    def failure_of(state: TaskState) -> str | None:
        answer = read_roster(state.output.completion)
        return score_roster(state.epoch, by_id[str(state.sample_id)], answer).failure

    return _scorer_named("lawful_roster", failure_of)

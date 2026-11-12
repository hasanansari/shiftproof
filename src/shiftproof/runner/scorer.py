"""Shows in Inspect what the scoring core says. It judges nothing itself."""

from collections.abc import Sequence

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
from shiftproof.scoring.answers import read_answer
from shiftproof.scoring.score import score_case


def exact_match(key: Sequence[KeyEntry]) -> Scorer:
    entries = {entry.id: entry for entry in key}

    async def judge(state: TaskState, target: Target) -> Score:
        completion = state.output.completion
        entry = entries[str(state.sample_id)]
        scored = score_case(state.epoch, entry, read_answer(completion))
        return Score(
            value=CORRECT if scored.is_exact() else INCORRECT,
            answer=completion,
            metadata={"failure": scored.failure},
        )

    # Inspect writes the arguments of a scorer into the log. This function has none,
    # which keeps the key out of it.
    def without_arguments() -> Scorer:
        return judge

    register = scorer(metrics=[accuracy()], name="exact_match")
    registered: Scorer = register(without_arguments)()
    return registered

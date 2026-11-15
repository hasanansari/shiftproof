"""The Inspect task for Suite B: cover a sick call, with a chance to repair the answer.

It takes situations and not their directory, because the key lies there too.
"""

import json
from collections.abc import Sequence
from operator import attrgetter

from inspect_ai import Task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageUser
from inspect_ai.solver import Generate, Solver, TaskState, solver

from shiftproof.cover.answers import read_decision
from shiftproof.cover.feedback import what_is_wrong
from shiftproof.cover.situation import Situation
from shiftproof.cover_report import render_situation
from shiftproof.runner.cover_prompt import PROMPT_VERSION, feedback_text, task_text
from shiftproof.scoring.answers import RulesMode

TASK_NAME = "suite_b"


def answer_and_repair(attempts: int) -> Solver:
    """Checks each answer and asks again until it passes, is a refusal or was the last.

    The checking is that of the core, and neither the key nor its solver is used.
    """

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        situation = Situation.model_validate(state.metadata["situation"])
        for _ in range(attempts - 1):
            state = await generate(state)
            wrong = what_is_wrong(situation, read_decision(state.output.completion))
            if wrong is None:
                return state
            state.messages.append(ChatMessageUser(content=feedback_text(wrong)))
        return await generate(state)

    return solve


def _sample(situation: Situation, rules: RulesMode) -> Sample:
    return Sample(
        id=situation.rota.id,
        input=task_text(situation, rules),
        # For the checks between two attempts. The model is shown the same facts.
        metadata={"situation": json.loads(render_situation(situation))},
    )


def suite_b(
    situations: Sequence[Situation],
    rules: RulesMode,
    attempts: int,
    fingerprint: str,
    limit: int | None = None,
) -> Task:
    asked = sorted(situations, key=attrgetter("rota.id"))[:limit]
    samples = [_sample(situation, rules) for situation in asked]
    return Task(
        name=TASK_NAME,
        dataset=MemoryDataset(samples, name="situations"),
        # As a decorator, solver would be an error for mypy where Inspect is missing.
        solver=solver(answer_and_repair)(attempts),
        metadata={
            "prompt_version": PROMPT_VERSION,
            "rules": rules.value,
            "attempts": attempts,
            "set": fingerprint,
        },
    )

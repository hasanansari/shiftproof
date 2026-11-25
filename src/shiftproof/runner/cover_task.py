"""The Inspect task for Suite B: cover a sick call, with a chance to repair the answer.

It takes situations and not their directory, because the key lies there too.
"""

import json
from collections.abc import Mapping, Sequence
from operator import attrgetter
from pathlib import Path

from inspect_ai import Task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import Solver, solver

from shiftproof.cover.answers import read_decision
from shiftproof.cover.feedback import what_is_wrong
from shiftproof.cover.situation import Situation
from shiftproof.cover_report import render_situation
from shiftproof.runner.cover_prompt import PROMPT_VERSION, feedback_text, task_text
from shiftproof.runner.repair import asking_again, export_attempts
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.attempts import AttemptsFile

TASK_NAME = "suite_b"


def _feedback(metadata: Mapping[str, object], reply: str) -> str | None:
    """The checking is that of the core, and neither the key nor its solver is used."""
    situation = Situation.model_validate(metadata["situation"])
    wrong = what_is_wrong(situation, read_decision(reply))
    return feedback_text(wrong) if wrong else None


def answer_and_repair(attempts: int) -> Solver:
    """Asks again until an answer passes, is a refusal or was the last."""
    return asking_again(attempts, _feedback)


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


def export_cover_log(log_file: Path) -> AttemptsFile:
    return export_attempts(log_file, TASK_NAME)

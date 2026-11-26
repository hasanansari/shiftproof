"""The Inspect task for Suite C: fill a week of slots, with chances to repair it.

It takes briefs and not their directory, because the key lies there too.
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from inspect_ai import Task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import Solver, solver

from shiftproof.roster.answers import read_roster
from shiftproof.roster.brief import Brief
from shiftproof.roster.feedback import what_is_wrong
from shiftproof.roster_report import render_brief
from shiftproof.runner.repair import asking_again, export_attempts
from shiftproof.runner.roster_prompt import PROMPT_VERSION, feedback_text, task_text
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.attempts import AttemptsFile
from shiftproof.scoring.matching import first_by_id

TASK_NAME = "suite_c"


def _feedback(metadata: Mapping[str, object], reply: str) -> str | None:
    """The checking is that of the core, which gets the brief and never the key."""
    brief = Brief.model_validate(metadata["brief"])
    wrong = what_is_wrong(brief, read_roster(reply))
    return feedback_text(wrong) if wrong else None


def fill_and_repair(attempts: int) -> Solver:
    """Asks again until an answer passes or was the last."""
    return asking_again(attempts, _feedback)


def _sample(brief: Brief, rules: RulesMode) -> Sample:
    return Sample(
        id=brief.id,
        input=task_text(brief, rules),
        # For the checks between two attempts. The model is shown the same facts.
        metadata={"brief": json.loads(render_brief(brief))},
    )


def suite_c(
    briefs: Sequence[Brief],
    rules: RulesMode,
    attempts: int,
    fingerprint: str,
    limit: int | None = None,
) -> Task:
    asked = first_by_id(briefs, limit)
    samples = [_sample(brief, rules) for brief in asked]
    return Task(
        name=TASK_NAME,
        dataset=MemoryDataset(samples, name="briefs"),
        # As a decorator, solver would be an error for mypy where Inspect is missing.
        solver=solver(fill_and_repair)(attempts),
        metadata={
            "prompt_version": PROMPT_VERSION,
            "rules": rules.value,
            "attempts": attempts,
            "set": fingerprint,
        },
    )


def export_roster_log(log_file: Path) -> AttemptsFile:
    return export_attempts(log_file, TASK_NAME)

"""The Inspect task for Suite A: find the violations in a rota.

It takes rotas and not the directory they come from, because the key lies there too.
"""

from collections.abc import Sequence

from inspect_ai import Task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import generate

from shiftproof.model import Rota
from shiftproof.runner.prompt import PROMPT_VERSION, task_text
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.matching import first_by_id

TASK_NAME = "suite_a"


def suite_a(
    rotas: Sequence[Rota],
    rules: RulesMode,
    fingerprint: str,
    limit: int | None = None,
) -> Task:
    asked = first_by_id(rotas, limit)
    samples = [Sample(id=rota.id, input=task_text(rota, rules)) for rota in asked]
    return Task(
        name=TASK_NAME,
        dataset=MemoryDataset(samples, name="rotas"),
        solver=generate(),
        metadata={
            "prompt_version": PROMPT_VERSION,
            "rules": rules.value,
            "set": fingerprint,
        },
    )

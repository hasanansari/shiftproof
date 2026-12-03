"""The repair loop of Suite C, with replies written in advance."""

import ast
import json
from collections.abc import Sequence
from pathlib import Path

import pytest

pytest.importorskip("inspect_ai")

from inspect_ai.log import EvalLog, EvalSample

from shiftproof.roster.brief import Brief
from shiftproof.roster_report import render_brief
from shiftproof.runner.roster_prompt import PROMPT_VERSION, feedback_text, task_text
from shiftproof.runner.roster_task import export_roster_log, suite_c
from shiftproof.runner.run import ask
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.attempts import RunWithAttempts
from tests.builders import SOME_SET, rosters
from tests.scripted_model import Script, only_sample, reading_from
from tests.test_architecture import PACKAGE, modules_named_by
from tests.test_roster_scoring import LAWFUL, assigned, renamed

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

CASES = [renamed("a"), renamed("b", slots=3), renamed("c", slots=2)]
BRIEFS = [case.brief for case in CASES]
ID_OF_TEXT = {task_text(brief, RulesMode.GIVEN): brief.id for brief in BRIEFS}
FIRST, SECOND, THIRD, FOURTH = LAWFUL
RIGHT = json.dumps(assigned(*LAWFUL))
SHORT_NIGHT = json.dumps(assigned(FIRST, SECOND, ("s03", "e02", 0), FOURTH))
FOUND_THEN = (
    "VIOLATION e02 2026-11-02 daily_rest: longest rest in the 24 hours from a shift "
    "start is 9h30m, 11h required [Working Time Regulations 1998, reg. 10]\n"
)


def ask_the_script(
    script: Script, attempts: int, logs: Path, epochs: int = 1
) -> EvalLog:
    asked = [brief for brief in BRIEFS if brief.id in script]
    task = suite_c(asked, RulesMode.GIVEN, attempts, SOME_SET)
    return ask(task, reading_from(script, ID_OF_TEXT), epochs, logs)


def converse(replies: Sequence[str], attempts: int, logs: Path) -> EvalSample:
    """The script ends with the replies, so one question too many is an error."""
    return only_sample(ask_the_script({"a": replies}, attempts, logs))


def said_in(sample: EvalSample) -> Sequence[tuple[str, str]]:
    question, *others = [(each.role, each.text) for each in sample.messages]
    assert question == ("user", task_text(BRIEFS[0], RulesMode.GIVEN))
    return others


@pytest.mark.parametrize("attempts", [1, 3])
def test_a_pass_on_the_first_attempt_ends_the_case(
    attempts: int, tmp_path: Path
) -> None:
    sample = converse([RIGHT], attempts, tmp_path)
    assert said_in(sample) == [("assistant", RIGHT)]


@pytest.mark.parametrize(
    ("reply", "wrong"),
    [
        pytest.param(
            json.dumps(assigned(FIRST, THIRD)),
            "slots left empty: s02, s04\n",
            id="lawful with two slots left empty",
        ),
        pytest.param(
            f"Here you are:\n{RIGHT}",
            "the answer could not be read: not one JSON object: "
            "expected value at line 1 column 1\n",
            id="unreadable",
        ),
        pytest.param(
            json.dumps(assigned(*LAWFUL, ("s05", "e01", 0))),
            "slots that do not exist: s05\n",
            id="unknown slot",
        ),
        pytest.param(
            json.dumps(assigned(*LAWFUL, FOURTH)),
            "slots given more than once: s04\n",
            id="slot given twice",
        ),
        pytest.param(
            json.dumps(assigned(*LAWFUL[:3], ("s04", "e03", 0))),
            "employees that do not exist: e03\n",
            id="unknown employee",
        ),
        pytest.param(
            json.dumps(assigned(FIRST, ("s02", "e01", 20), THIRD, FOURTH)),
            "e01 has s01 and s02, which overlap\n",
            id="overlap",
        ),
        pytest.param(SHORT_NIGHT, FOUND_THEN, id="unlawful"),
    ],
)
def test_an_answer_that_fails_is_repaired(
    reply: str, wrong: str, tmp_path: Path
) -> None:
    sample = converse([reply, RIGHT], 3, tmp_path)
    assert said_in(sample) == [
        ("assistant", reply),
        ("user", feedback_text(wrong)),
        ("assistant", RIGHT),
    ]


def test_an_answer_that_is_never_lawful_uses_up_the_attempts(tmp_path: Path) -> None:
    again = ("user", feedback_text(FOUND_THEN))
    answer = ("assistant", SHORT_NIGHT)
    sample = converse([SHORT_NIGHT] * 3, 3, tmp_path)
    assert said_in(sample) == [answer, again, answer, again, answer]


def test_a_single_attempt_gets_no_feedback(tmp_path: Path) -> None:
    sample = converse([SHORT_NIGHT], 1, tmp_path)
    assert said_in(sample) == [("assistant", SHORT_NIGHT)]


def test_the_task_has_one_sample_for_each_case_and_nothing_of_the_key() -> None:
    cases = rosters(1, 1)
    briefs = [case.brief for case in cases]
    task = suite_c(briefs[::-1], RulesMode.GIVEN, 3, SOME_SET)
    samples = list(task.dataset)
    assert [sample.id for sample in samples] == [case.id for case in cases]
    for sample, brief in zip(samples, briefs, strict=True):
        assert (sample.input, sample.target) == (task_text(brief, RulesMode.GIVEN), "")
        # The metadata is the file in cases/, which a test compares with the key.
        file = json.loads(render_brief(brief))
        assert sample.metadata == {"brief": file}
        assert Brief.model_validate(file) == brief


def test_a_limit_takes_the_first_cases_in_id_order() -> None:
    task = suite_c(BRIEFS[::-1], RulesMode.GIVEN, 3, SOME_SET, limit=2)
    assert [sample.id for sample in task.dataset] == ["a", "b"]


@pytest.mark.parametrize(
    "module", ["runner/roster_task.py", "roster/feedback.py", "roster/judge.py"]
)
def test_the_loop_uses_neither_the_key_nor_the_reference(module: str) -> None:
    tree = ast.parse((PACKAGE / module).read_text(encoding="utf-8"))
    names = {name for node in ast.walk(tree) for name in modules_named_by(node)}
    assert "shiftproof.roster.brief" in names
    with_a_key = {"key", "score", "methods", "build"}
    assert not names & {f"shiftproof.roster.{name}" for name in with_a_key}


def test_export_has_every_attempt_and_adds_up_their_tokens(tmp_path: Path) -> None:
    script = {
        "a": [json.dumps(assigned(FIRST)), "e01 takes all.", RIGHT],
        "b": [f"```json\n{json.dumps(assigned(*LAWFUL[:3]))}\n```"],
        "c": ["no " * 5000, "no " * 5000, "no " * 5000],
    }
    log = ask_the_script(script, 3, tmp_path, epochs=2)
    exported = export_roster_log(Path(log.location))
    assert exported.meta is not None
    assert exported.meta.model_dump(mode="json") == {
        "model": "mockllm/model",
        "prompt_version": PROMPT_VERSION,
        "rules": "given",
        "epochs": 2,
        "cases": 3,
        "attempts": 3,
        "settings": {},
        "max_connections": None,
        "set": SOME_SET,
    }
    one, three = 1000, 1000 + 2000 + 3000
    run = {
        "tokens": {"input": three + one + three, "output": 7 * 50},
        "cases": {
            "a": assigned(*LAWFUL),
            "b": assigned(*LAWFUL[:3]),
            "c": "no " * 5000,
        },
        "attempts": script,
    }
    assert exported.runs == (RunWithAttempts.model_validate(run),) * 2

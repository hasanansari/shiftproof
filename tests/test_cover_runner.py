"""The repair loop, with Inspect's mock model and replies written in advance."""

import ast
import json
from collections.abc import Mapping, Sequence
from itertools import pairwise
from pathlib import Path

import pytest

pytest.importorskip("inspect_ai")

from inspect_ai.log import EvalLog, EvalSample
from inspect_ai.model import ChatMessage, Model, ModelOutput, ModelUsage, get_model

from shiftproof.cover.answers import read_decision
from shiftproof.cover.feedback import what_is_wrong
from shiftproof.cover.situation import Situation
from shiftproof.cover_report import render_situation
from shiftproof.runner.cover_export import export_cover_log
from shiftproof.runner.cover_prompt import PROMPT_VERSION, feedback_text, task_text
from shiftproof.runner.cover_task import suite_b
from shiftproof.runner.run import ask
from shiftproof.scoring.answers import NoAnswersError, RulesMode
from shiftproof.scoring.attempts import RunWithAttempts
from tests.builders import SOME_SET, covers
from tests.test_architecture import PACKAGE, modules_named_by
from tests.test_cover_scoring import REFUSAL, giving

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

CASES = covers(1, 1)
SITUATIONS = [case.situation for case in CASES]
ID_OF_TEXT = {task_text(each, RulesMode.GIVEN): each.rota.id for each in SITUATIONS}
Script = Mapping[str, Sequence[str]]

# In this case e02 to e05 can cover with a break of 30 minutes. A cover by e06 needs
# review, e01 and e08 are at work, and e07 is sick.
CASE = CASES[1]
LAWFUL = json.dumps(giving("e03"))
UNLAWFUL = json.dumps(giving("e06"))
WITHOUT_A_BREAK = json.dumps(giving("e03", 0))
NOBODY = json.dumps(REFUSAL)


def reading_from(script: Script) -> Model:
    """Gives the next reply for the case, with more input tokens for each attempt."""

    def reply(messages: list[ChatMessage], *_: object) -> ModelOutput:
        case_id = ID_OF_TEXT[messages[0].text]
        number = sum(message.role == "assistant" for message in messages)
        output = ModelOutput.from_content("scripted", script[case_id][number])
        output.usage = ModelUsage(input_tokens=1000 * (number + 1), output_tokens=50)
        return output

    model: Model = get_model("mockllm/model", custom_outputs=reply)
    return model


def ask_the_script(
    script: Script, attempts: int, logs: Path, epochs: int = 1
) -> EvalLog:
    asked = [each for each in SITUATIONS if each.rota.id in script]
    task = suite_b(asked, RulesMode.GIVEN, attempts, SOME_SET)
    return ask(task, reading_from(script), epochs, logs)


def converse(replies: Sequence[str], attempts: int, logs: Path) -> EvalSample:
    log = ask_the_script({CASE.key.id: replies}, attempts, logs)
    assert log.samples
    (sample,) = log.samples
    return sample


@pytest.mark.parametrize(
    ("replies", "attempts"),
    [
        pytest.param([LAWFUL], 3, id="lawful at once"),
        pytest.param([UNLAWFUL, LAWFUL], 3, id="unlawful, then lawful"),
        pytest.param([WITHOUT_A_BREAK, LAWFUL], 3, id="repaired by a break"),
        pytest.param(["Ask e03.", LAWFUL], 3, id="unreadable, then lawful"),
        pytest.param(["", LAWFUL], 3, id="empty, then lawful"),
        pytest.param([json.dumps(giving("nemo")), LAWFUL], 3, id="unknown employee"),
        pytest.param([json.dumps(giving("e07")), LAWFUL], 3, id="sick employee"),
        pytest.param([json.dumps(giving("e01")), LAWFUL], 3, id="overlap"),
        pytest.param([UNLAWFUL, WITHOUT_A_BREAK, UNLAWFUL], 3, id="never lawful"),
        pytest.param([NOBODY], 3, id="a refusal, although four could"),
        pytest.param([UNLAWFUL, NOBODY], 3, id="unlawful, then a refusal"),
        pytest.param([UNLAWFUL], 1, id="unlawful with a single attempt"),
        pytest.param([LAWFUL], 1, id="lawful with a single attempt"),
        pytest.param([UNLAWFUL] * 4 + [LAWFUL], 5, id="lawful on the fifth attempt"),
    ],
)
def test_conversation(replies: Sequence[str], attempts: int, tmp_path: Path) -> None:
    """The script has no reply left, so one question too many would end in an error."""
    sample = converse(replies, attempts, tmp_path)
    question, *others = [(each.role, each.text) for each in sample.messages]
    assert question == ("user", task_text(CASE.situation, RulesMode.GIVEN))

    expected = [("assistant", replies[0])]
    for before, reply in pairwise(replies):
        wrong = what_is_wrong(CASE.situation, read_decision(before))
        assert wrong
        expected += [("user", feedback_text(wrong)), ("assistant", reply)]
    assert others == expected
    assert sample.output.completion == replies[-1]


def test_the_task_has_one_sample_for_each_case_and_nothing_of_the_key() -> None:
    task = suite_b(SITUATIONS[::-1], RulesMode.GIVEN, 3, SOME_SET)
    samples = list(task.dataset)
    assert [sample.id for sample in samples] == [case.key.id for case in CASES]
    for sample, case in zip(samples, CASES, strict=True):
        assert sample.input == task_text(case.situation, RulesMode.GIVEN)
        assert sample.target == ""
        # The metadata is the file in cases/, which a test compares with the key.
        file = json.loads(render_situation(case.situation))
        assert sample.metadata == {"situation": file}
        assert Situation.model_validate(file) == case.situation


def test_a_limit_takes_the_first_cases_in_id_order() -> None:
    task = suite_b(SITUATIONS[::-1], RulesMode.GIVEN, 3, SOME_SET, limit=2)
    assert [sample.id for sample in task.dataset] == ["cover-001", "cover-002"]


@pytest.mark.parametrize("module", ["runner/cover_task.py", "cover/feedback.py"])
def test_the_loop_uses_neither_the_key_nor_its_solver(module: str) -> None:
    tree = ast.parse((PACKAGE / module).read_text(encoding="utf-8"))
    names = {name for node in ast.walk(tree) for name in modules_named_by(node)}
    assert "shiftproof.cover.situation" in names
    assert not names & {"shiftproof.cover.key", "shiftproof.cover.solver"}


SCRIPT = {
    "cover-001": [json.dumps(giving("e01")), NOBODY],
    "cover-002": [UNLAWFUL, "Ask e03.", f"```json\n{LAWFUL}\n```"],
    "cover-003": [NOBODY],
    "cover-004": [json.dumps(giving("e07"))] * 3,
}


def test_export_has_every_attempt_and_adds_up_their_tokens(tmp_path: Path) -> None:
    log = ask_the_script(SCRIPT, 3, tmp_path, epochs=2)
    exported = export_cover_log(Path(log.location))
    assert exported.meta is not None
    assert exported.meta.model_dump(mode="json") == {
        "model": "mockllm/model",
        "prompt_version": PROMPT_VERSION,
        "rules": "given",
        "epochs": 2,
        "cases": 4,
        "attempts": 3,
        "set": SOME_SET,
    }
    one, two, three = 1000, 3000, 6000
    run = {
        "tokens": {"input": two + three + one + three, "output": 9 * 50},
        "cases": {
            "cover-001": REFUSAL,
            "cover-002": giving("e03"),
            "cover-003": REFUSAL,
            "cover-004": giving("e07"),
        },
        "attempts": SCRIPT,
    }
    assert exported.runs == (RunWithAttempts.model_validate(run),) * 2


def test_an_unreadable_last_attempt_is_exported_as_text(tmp_path: Path) -> None:
    log = ask_the_script({CASE.key.id: [UNLAWFUL, "no " * 5000]}, 2, tmp_path)
    (run,) = export_cover_log(Path(log.location)).runs
    assert run.cases == {CASE.key.id: "no " * 5000}
    assert run.attempts == {CASE.key.id: (UNLAWFUL, "no " * 5000)}


def test_a_log_without_the_limit_on_attempts_is_not_one_of_ours(tmp_path: Path) -> None:
    task = suite_b([CASE.situation], RulesMode.GIVEN, 1, SOME_SET)
    task.metadata = {}
    log = ask(task, reading_from({CASE.key.id: [LAWFUL]}), 1, tmp_path)
    with pytest.raises(NoAnswersError, match="is not the log of a shiftproof run"):
        export_cover_log(Path(log.location))

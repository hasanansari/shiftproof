"""A limit on the tokens of an answer reaches the model and stays with the answers."""

import json
from pathlib import Path

import pytest

pytest.importorskip("inspect_ai")

from inspect_ai.model import GenerateConfig, ModelOutput, get_model

from shiftproof.runner import run
from tests.built_sets import BuiltSets, command

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

MODEL = ("--model", "mockllm/model", "--limit", 2)
LINE = "\ntoken limit for each answer: 50,000\n"


@pytest.fixture
def limits_sent(monkeypatch: pytest.MonkeyPatch) -> list[int | None]:
    """One entry for each call, whose reply is an object that was cut short."""
    sent: list[int | None] = []

    def cut_short(*arguments: object) -> ModelOutput:
        config = arguments[-1]
        assert isinstance(config, GenerateConfig)
        sent.append(config.max_tokens)
        return ModelOutput.from_content("scripted", '{"cl', stop_reason="max_tokens")

    scripted = get_model("mockllm/model", custom_outputs=cut_short)
    monkeypatch.setattr(run, "get_model", lambda _: scripted)
    return sent


def report_of_a_run(sets: BuiltSets, out: Path, *options: object) -> str:
    arguments = (*sets.suite.group, "run", sets.first, *MODEL, "--out", out, *options)
    result = command(*arguments)
    assert result.exit_code == 0, result.output
    return result.stdout


def limit_in(answers: Path) -> object:
    return json.loads(answers.read_bytes())["meta"]["max_tokens"]


def test_every_call_has_the_limit_and_the_answers_name_it(
    sets: BuiltSets, limits_sent: list[int | None], tmp_path: Path
) -> None:
    out = tmp_path / "out"
    text = report_of_a_run(sets, out, "--max-tokens", 50_000)
    calls_for_a_case = 3 if sets.suite.group else 1
    assert limits_sent == [50_000] * 2 * calls_for_a_case
    assert LINE in text
    assert limit_in(out / "answers.json") == 50_000


def test_an_answer_that_was_cut_is_no_answer(
    sets: BuiltSets, limits_sent: list[int | None], tmp_path: Path
) -> None:
    text = report_of_a_run(sets, tmp_path / "out", "--max-tokens", 50_000)
    assert "\nfailures: 2 no answer\n" in text


def test_export_finds_the_limit_in_the_log(
    sets: BuiltSets, limits_sent: list[int | None], tmp_path: Path
) -> None:
    out, again = tmp_path / "out", tmp_path / "again.json"
    report_of_a_run(sets, out, "--max-tokens", 50_000)
    (log,) = (out / "logs").iterdir()
    exported = command(*sets.suite.group, "export", log, "--out", again)
    assert exported.exit_code == 0, exported.output
    assert again.read_bytes() == (out / "answers.json").read_bytes()


def test_without_the_option_no_limit_is_sent_or_reported(
    sets: BuiltSets, limits_sent: list[int | None], tmp_path: Path
) -> None:
    out = tmp_path / "out"
    assert "token limit" not in report_of_a_run(sets, out)
    assert set(limits_sent) == {None}
    assert limit_in(out / "answers.json") is None

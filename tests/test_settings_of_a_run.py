"""The settings reach the model in every attempt and stay with the answers."""

import asyncio
import json
from pathlib import Path

import pytest

pytest.importorskip("inspect_ai")

from inspect_ai.model import GenerateConfig, ModelOutput, get_model

from shiftproof.runner import run
from shiftproof.scoring.settings import Settings
from tests.built_sets import BuiltSets
from tests.test_settings import EXAMPLES, each_setting, options_for

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

MODEL = ("--model", "mockllm/model", "--limit", 2)
# Where Inspect has another name for a setting.
NAME_IN_INSPECT = {"sampling_seed": "seed"}


class Calls:
    """Gives a reply that was cut short, and remembers how it was asked for."""

    def __init__(self) -> None:
        self.configs: list[GenerateConfig] = []
        self.open = self.most_open = 0

    async def reply(self, *arguments: object) -> ModelOutput:
        config = arguments[-1]
        assert isinstance(config, GenerateConfig)
        self.configs.append(config)
        self.open += 1
        self.most_open = max(self.most_open, self.open)
        # Long enough for another case to ask in the meantime.
        await asyncio.sleep(0.05)
        self.open -= 1
        return ModelOutput.from_content("scripted", '{"cl', stop_reason="max_tokens")

    def sent(self, name: str) -> list[object]:
        known_as = NAME_IN_INSPECT.get(name, name)
        return [getattr(config, known_as) for config in self.configs]


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Calls:
    calls = Calls()
    scripted = get_model("mockllm/model", custom_outputs=calls.reply)
    monkeypatch.setattr(run, "get_model", lambda _: scripted)
    return calls


def report_of_a_run(sets: BuiltSets, out: Path, *options: object) -> str:
    result = sets.run_command(*MODEL, "--out", out, *options)
    assert result.exit_code == 0, result.output
    return result.stdout


def meta_in(out: Path) -> dict[str, object]:
    meta: dict[str, object] = json.loads((out / "answers.json").read_bytes())["meta"]
    return meta


@each_setting
def test_every_call_has_the_setting_and_the_answers_name_it(
    sets: BuiltSets, calls: Calls, tmp_path: Path, name: str
) -> None:
    value, words, _ = EXAMPLES[name]
    text = report_of_a_run(sets, tmp_path / "out", *options_for(name))
    calls_for_a_case = 3 if sets.suite.group else 1
    assert calls.sent(name) == [value] * 2 * calls_for_a_case
    assert f"\nsettings: {words}\n" in text
    assert meta_in(tmp_path / "out")["settings"] == {name: value}


def test_export_finds_everything_in_the_log(
    sets: BuiltSets, calls: Calls, tmp_path: Path
) -> None:
    out, again = tmp_path / "out", tmp_path / "again.json"
    report_of_a_run(sets, out, *options_for(*EXAMPLES), "--max-connections", 1)
    (log,) = (out / "logs").iterdir()
    exported = sets.export(log, again)
    assert exported.exit_code == 0, exported.output
    assert again.read_bytes() == (out / "answers.json").read_bytes()
    assert meta_in(out)["settings"] == {
        name: example.value for name, example in EXAMPLES.items()
    }


def test_an_answer_that_was_cut_is_no_answer(
    sets: BuiltSets, calls: Calls, tmp_path: Path
) -> None:
    text = report_of_a_run(sets, tmp_path / "out", *options_for("max_tokens"))
    assert "\nfailures: 2 no answer\n" in text


def test_without_options_nothing_is_sent_or_reported(
    sets: BuiltSets, calls: Calls, tmp_path: Path
) -> None:
    text = report_of_a_run(sets, tmp_path / "out")
    assert "settings" not in text
    assert "requests at once" not in text
    for name in (*Settings.model_fields, "max_connections"):
        assert set(calls.sent(name)) == {None}
    meta = meta_in(tmp_path / "out")
    assert (meta["settings"], meta["max_connections"]) == ({}, None)


def test_one_connection_asks_one_question_at_a_time(
    sets: BuiltSets, calls: Calls, tmp_path: Path
) -> None:
    report_of_a_run(sets, tmp_path / "usual")
    assert calls.most_open == 2
    calls.most_open = 0
    text = report_of_a_run(sets, tmp_path / "out", "--max-connections", 1)
    assert calls.most_open == 1
    assert "\nrequests at once: at most 1\n" in text
    assert meta_in(tmp_path / "out")["max_connections"] == 1

"""Runs with Inspect's mock model, without a real one and without the network."""

import json
import shutil
import signal
from collections import Counter
from collections.abc import Iterator, Mapping
from datetime import timedelta
from pathlib import Path
from typing import NamedTuple

import pytest
from typer.testing import CliRunner, Result

pytest.importorskip("inspect_ai")

from inspect_ai import Task
from inspect_ai.log import EvalLog, read_eval_log
from inspect_ai.model import ChatMessage, Model, ModelOutput, ModelUsage, get_model

from shiftproof.case_set import set_fingerprint
from shiftproof.cases.build import Case, build_cases
from shiftproof.cases.targets import Margin
from shiftproof.cli import app
from shiftproof.model import Rota
from shiftproof.report import as_json
from shiftproof.runner import run
from shiftproof.runner.prompt import task_text
from shiftproof.runner.task import suite_a
from shiftproof.scoring.answers import RulesMode, read_predictions
from shiftproof.scoring.key import read_key
from shiftproof.scoring.score import FailureKind
from shiftproof.scoring.summary import score_runs
from tests.builders import SOME_SET

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

CASES = build_cases(1, 1)
CASE_OF_TEXT = {task_text(case.rota, RulesMode.GIVEN): case.id for case in CASES}
VIOLATING = [case for case in CASES if case.answer]
CLEAN = [case for case in CASES if not case.answer]
# What Inspect reports for one reply. The tokens read from a cache come on top.
USAGE = ModelUsage(input_tokens=1000, input_tokens_cache_read=200, output_tokens=50)
ask = run.ask


def right(case: Case) -> str:
    fields = {"rule_id", "employee_id", "business_date"}
    claims = [each.model_dump(mode="json", include=fields) for each in case.answer]
    return json.dumps({"claims": claims})


def a_day_late(case: Case) -> str:
    (answer,) = case.answer
    late = answer.model_copy(
        update={"business_date": answer.business_date + timedelta(days=1)}
    )
    return right(case.model_copy(update={"answer": (late,)}))


# Replies that fail in different ways, and one right answer in a fenced block.
SCRIPT = {case.id: right(case) for case in CASES} | {
    VIOLATING[0].id: f"```json\n{right(VIOLATING[0])}\n```",
    VIOLATING[1].id: right(CLEAN[0]),
    VIOLATING[2].id: f"I found this:\n{right(VIOLATING[2])}",
    VIOLATING[3].id: "",
    VIOLATING[4].id: '{"violations": []}',
    VIOLATING[5].id: a_day_late(VIOLATING[5]),
    CLEAN[1].id: right(VIOLATING[0]),
}
FAILURES = {
    VIOLATING[1].id: FailureKind.MISSED,
    VIOLATING[2].id: FailureKind.NO_ANSWER,
    VIOLATING[3].id: FailureKind.NO_ANSWER,
    VIOLATING[4].id: FailureKind.NO_ANSWER,
    VIOLATING[5].id: FailureKind.WRONG_DATE,
    CLEAN[1].id: FailureKind.FALSE_ALARM,
}


def command(*arguments: object) -> Result:
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


def reading_from(script: Mapping[str, str]) -> Model:
    def reply(messages: list[ChatMessage], *_: object) -> ModelOutput:
        (message,) = messages
        output = ModelOutput.from_content(
            "scripted", script[CASE_OF_TEXT[message.text]]
        )
        output.usage = USAGE.model_copy()
        return output

    model: Model = get_model("mockllm/model", custom_outputs=reply)
    return model


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> None:
    def ask_the_script(task: Task, _: str, epochs: int, logs: Path) -> EvalLog:
        return ask(task, reading_from(SCRIPT), epochs, logs)

    monkeypatch.setattr(run, "ask", ask_the_script)


@pytest.fixture(scope="module")
def cases_directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("cases")
    assert (
        command("cases", "--seed", 1, "--copies", 1, "--out", directory).exit_code == 0
    )
    return directory


class Finished(NamedTuple):
    result: Result
    out: Path

    def log_file(self) -> Path:
        (path,) = (self.out / "logs").iterdir()
        return path


@pytest.fixture
def finished(scripted: None, cases_directory: Path, tmp_path: Path) -> Finished:
    out = tmp_path / "out"
    options = ("--model", "mockllm/model", "--epochs", 2, "--out", out)
    result = command("run", cases_directory, *options)
    assert result.exit_code == 0, result.output
    return Finished(result, out)


def test_the_task_has_one_sample_for_each_rota_and_no_key(
    cases_directory: Path,
) -> None:
    files = sorted((cases_directory / "rotas").iterdir())
    rotas = [Rota.model_validate_json(path.read_bytes()) for path in files]
    task = suite_a(rotas[::-1], RulesMode.GIVEN, SOME_SET)
    assert [sample.id for sample in task.dataset] == [path.stem for path in files]
    for sample, rota in zip(task.dataset, rotas, strict=True):
        assert sample.input == task_text(rota, RulesMode.GIVEN)
        assert (sample.target, sample.metadata) == ("", None)


def test_a_limit_takes_the_first_rotas_in_id_order() -> None:
    task = suite_a(
        [case.rota for case in CASES[::-1]], RulesMode.GIVEN, SOME_SET, limit=3
    )
    assert [sample.id for sample in task.dataset] == [
        "case-001",
        "case-002",
        "case-003",
    ]


def test_answers_file_has_the_replies_and_where_they_come_from(
    finished: Finished, cases_directory: Path
) -> None:
    document = json.loads((finished.out / "answers.json").read_bytes())
    assert document["meta"] == {
        "model": "mockllm/model",
        "prompt_version": "v2",
        "rules": "given",
        "epochs": 2,
        "cases": 11,
        "settings": {},
        "max_connections": None,
        "set": set_fingerprint(cases_directory / "rotas"),
    }
    unreadable = (VIOLATING[2].id, VIOLATING[3].id)
    expected = {case.id: json.loads(right(case)) for case in CASES} | {
        VIOLATING[1].id: {"claims": []},
        VIOLATING[4].id: {"violations": []},
        VIOLATING[5].id: json.loads(a_day_late(VIOLATING[5])),
        CLEAN[1].id: json.loads(right(VIOLATING[0])),
        **{case_id: SCRIPT[case_id] for case_id in unreadable},
    }
    run = {"tokens": {"input": 11 * 1200, "output": 11 * 50}, "cases": expected}
    assert document["runs"] == [run, run]


def test_answers_file_is_json_in_the_layout_of_the_other_files(
    finished: Finished,
) -> None:
    written = (finished.out / "answers.json").read_text(encoding="utf-8")
    assert written == as_json(json.loads(written))


def test_report_counts_the_failures_and_is_the_one_that_score_prints(
    finished: Finished, cases_directory: Path
) -> None:
    text = finished.result.stdout
    assert text.startswith(
        "model: mockllm/model\nprompt v2, rules given, 2 epochs of 11"
    )
    kinds = "6 no answer, 2 missed, 2 false alarm, 2 wrong date"
    assert f"\nfailures: {kinds}\n" in text
    assert "\ntokens in run 2: 13,200 in, 550 out\n" in text
    answers = finished.out / "answers.json"
    assert command("score", cases_directory / "key.json", answers).stdout == text


def test_the_log_shows_the_same_passes_and_failures(finished: Finished) -> None:
    key = read_key(json.dumps([key_entry(case) for case in CASES]).encode())
    predictions = read_predictions((finished.out / "answers.json").read_bytes())
    failed = score_runs(key, predictions).failed_cases
    in_report = {(each.run, each.key.id): each.failure for each in failed}
    assert Counter(in_report.values()) == Counter([*FAILURES.values()] * 2)

    samples = read_eval_log(finished.log_file()).samples or []
    assert len(samples) == 22
    for sample in samples:
        score = (sample.scores or {})["exact_match"]
        failure = in_report.get((sample.epoch, str(sample.id)))
        assert score.value == ("I" if failure else "C")
        assert score.metadata == {"failure": failure}
        assert score.answer == SCRIPT[str(sample.id)]


def key_entry(case: Case) -> dict[str, object]:
    return case.model_dump(mode="json", exclude={"rota"})


def test_nothing_from_the_key_or_the_environment_is_written(
    scripted: None,
    cases_directory: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "marked-secret")
    marked = Path(shutil.copytree(cases_directory, tmp_path / "set"))
    key = json.loads((marked / "key.json").read_text())
    for entry in key:
        for each in entry["answer"]:
            each["employee_id"] = "marked-employee"
    (marked / "key.json").write_text(json.dumps(key))

    out = tmp_path / "out"
    result = command("run", marked, "--model", "mockllm/model", "--out", out)
    # The report is where the key may be seen, so the mark did reach the scoring.
    assert "marked-employee" in result.stdout
    (log_file,) = (out / "logs").iterdir()
    written = [
        (out / "answers.json").read_text(),
        read_eval_log(log_file, resolve_attachments=True).model_dump_json(),
    ]
    assert sorted(path.name for path in out.iterdir()) == ["answers.json", "logs"]
    words = ("marked-", Margin.JUST_UNDER, Margin.JUST_ENOUGH, '"margin"', '"family"')
    for text in written:
        assert "case-011" in text
        assert [word for word in words if word in text] == []


def test_export_gives_the_same_file_without_the_model(
    finished: Finished, tmp_path: Path
) -> None:
    again = tmp_path / "again.json"
    result = command("export", finished.log_file(), "--out", again)
    assert (result.exit_code, result.output) == (0, "")
    assert again.read_bytes() == (finished.out / "answers.json").read_bytes()


def test_a_long_reply_is_exported_whole(tmp_path: Path) -> None:
    # Inspect may keep long texts apart from the sample that they belong to.
    reply = "no " * 5000
    task = suite_a([CASES[0].rota], RulesMode.GIVEN, SOME_SET)
    log = ask(task, reading_from({"case-001": reply}), 1, tmp_path)
    assert command("export", log.location, "--out", tmp_path / "a.json").exit_code == 0
    (only,) = json.loads((tmp_path / "a.json").read_bytes())["runs"]
    assert only["cases"] == {"case-001": reply}


def test_a_limited_run_says_so(cases_directory: Path, tmp_path: Path) -> None:
    options = ("--model", "mockllm/model", "--limit", 3, "--rules", "unspecified")
    result = command("run", cases_directory, *options, "--out", tmp_path / "out")
    assert result.stdout.splitlines()[:4] == [
        "model: mockllm/model",
        "prompt v2, rules unspecified, 1 epoch of 3 cases",
        "not asked and not scored: 8 cases of the key",
        "3 cases, 1 run, with 95% intervals",
    ]
    assert "\nfailures: 3 no answer\n" in result.stdout


def test_readme_shows_the_start_of_a_real_mock_run(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    suite = tmp_path / "suite"
    command("cases", "--seed", 1, "--copies", 3, "--out", suite)
    options = ("--model", "mockllm/model", "--limit", 3, "--out", tmp_path / "out")
    lines = command("run", suite, *options).stdout.splitlines(keepends=True)
    _, _, after = readme.partition("The report of this mock run starts with:\n\n")
    assert after.startswith(f"```text\n{''.join(lines[:7])}```\n")


def test_a_model_name_with_a_comma_is_one_model(
    cases_directory: Path, tmp_path: Path
) -> None:
    name = "mockllm/a,mockllm/b"
    options = ("--model", name, "--limit", 1, "--out", tmp_path / "out")
    result = command("run", cases_directory, *options)
    assert result.stdout.startswith(f"model: {name}\n")


@pytest.mark.parametrize(
    ("model", "reason"),
    [
        pytest.param("nobody/x", "Model API nobody of model", id="unknown provider"),
        pytest.param("x", "Model name 'x' should be in the format", id="no provider"),
        pytest.param("", "Model name '' should be in the format", id="empty"),
    ],
)
def test_a_model_that_inspect_rejects_writes_nothing(
    model: str, reason: str, cases_directory: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    result = command("run", cases_directory, "--model", model, "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(reason)
    assert not out.exists()


def test_an_error_of_a_type_that_inspect_does_not_export_is_shown_as_well(
    cases_directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class NotExportedError(Exception):
        pass

    def without_a_key(_: str) -> Model:
        raise NotExportedError("[bold]ERROR[/bold]: no key for this provider")

    monkeypatch.setattr(run, "get_model", without_a_key)
    out = tmp_path / "out"
    result = command("run", cases_directory, "--model", "some/model", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == "ERROR: no key for this provider\n"
    assert not out.exists()


def test_a_run_that_breaks_off_leaves_a_log_and_no_answers(
    cases_directory: Path, tmp_path: Path
) -> None:
    # Inspect accepts this name, and then has no model to call.
    out = tmp_path / "out"
    result = command("run", cases_directory, "--model", "none", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert "\nthe run did not finish: No model specified" in result.stderr
    assert [path.name for path in out.iterdir()] == ["logs"]
    (log_file,) = (out / "logs").iterdir()
    exported = command("export", log_file, "--out", tmp_path / "answers.json")
    assert exported.exit_code == 2
    assert exported.stderr.startswith("the run did not finish: No model specified")
    assert not (tmp_path / "answers.json").exists()


@pytest.fixture
def ctrl_c_is_heard() -> Iterator[None]:
    # A shell starts its background jobs with Ctrl-C ignored, and Python leaves it so.
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, before)


def test_a_run_that_is_stopped_says_so_and_names_its_log(
    ctrl_c_is_heard: None,
    cases_directory: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def press_ctrl_c(*_: object) -> ModelOutput:
        signal.raise_signal(signal.SIGINT)
        return ModelOutput.from_content("scripted", "{}")

    stopped = get_model("mockllm/model", custom_outputs=press_ctrl_c)
    monkeypatch.setattr(run, "get_model", lambda _: stopped)
    out = tmp_path / "out"
    options = ("--model", "mockllm/model", "--limit", 1, "--out", out)
    result = command("run", cases_directory, *options)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.endswith(
        f"\nthe run was stopped before it finished\nits log is in {out / 'logs'}\n"
    )
    assert [path.name for path in out.iterdir()] == ["logs"]
    (log_file,) = (out / "logs").iterdir()
    assert read_eval_log(log_file).status == "cancelled"


def test_run_refuses_a_directory_in_use(cases_directory: Path, tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("mine")
    options = ("--model", "mockllm/model", "--out", tmp_path)
    result = command("run", cases_directory, *options)
    assert (result.exit_code, result.stderr) == (2, f"{tmp_path} is not empty\n")
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_run_refuses_a_set_that_has_changed_before_it_asks(
    cases_directory: Path, tmp_path: Path
) -> None:
    changed = Path(shutil.copytree(cases_directory, tmp_path / "set"))
    first = changed / "rotas" / "case-001.json"
    first.write_text(first.read_text().replace("Europe/London", "Europe/Dublin"))
    now, written = (
        set_fingerprint(directory / "rotas")[:12]
        for directory in (changed, cases_directory)
    )
    out = tmp_path / "out"
    result = command("run", changed, "--model", "mockllm/model", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        f"the files in {changed / 'rotas'} have changed since they were written: "
        f"their fingerprint is {now}, and the set of the key has {written}\n"
    )
    assert not out.exists()


def test_run_on_a_set_without_a_manifest_says_so_and_still_records_the_set(
    cases_directory: Path, tmp_path: Path
) -> None:
    older = Path(shutil.copytree(cases_directory, tmp_path / "set"))
    (older / "manifest.json").unlink()
    out = tmp_path / "out"
    result = command("run", older, "--model", "mockllm/model", "--out", out)
    assert result.exit_code == 0
    note = "set not verified: there is no manifest.json next to the key\n"
    assert result.stderr.startswith(note)
    document = json.loads((out / "answers.json").read_bytes())
    assert document["meta"]["set"] == set_fingerprint(older / "rotas")


def test_run_refuses_a_set_without_rotas(tmp_path: Path) -> None:
    options = ("--model", "mockllm/model", "--out", tmp_path / "out")
    result = command("run", tmp_path, *options)
    assert result.exit_code == 2
    assert result.stderr == f"there are no rotas in {tmp_path / 'rotas'}\n"


def test_answers_survive_a_key_that_does_not_match(
    scripted: None, cases_directory: Path, tmp_path: Path
) -> None:
    changed = Path(shutil.copytree(cases_directory, tmp_path / "set"))
    (changed / "key.json").unlink()
    out = tmp_path / "out"
    result = command("run", changed, "--model", "mockllm/model", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert f"cannot read {changed / 'key.json'}" in result.stderr
    assert command("score", cases_directory / "key.json", out / "answers.json").stdout


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        pytest.param("a.eval", None, "cannot read {}: No such file", id="missing"),
        pytest.param("a.eval", "no", "{} is not an Inspect log", id="not a log"),
        pytest.param("a.json", "{}", "{} is not an Inspect log", id="other JSON"),
    ],
)
def test_export_refuses_what_is_not_a_log(
    name: str, content: str | None, reason: str, tmp_path: Path
) -> None:
    log_file = tmp_path / name
    if content is not None:
        log_file.write_text(content)
    result = command("export", log_file, "--out", tmp_path / "answers.json")
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(reason.format(log_file))


def test_export_refuses_the_log_of_another_task(tmp_path: Path) -> None:
    task = suite_a([CASES[0].rota], RulesMode.GIVEN, SOME_SET)
    task.metadata = {}
    log = ask(task, reading_from(SCRIPT), 1, tmp_path)
    result = command("export", log.location, "--out", tmp_path / "answers.json")
    assert result.exit_code == 2
    assert "is not the log of a shiftproof run\nprompt_version: " in result.stderr


def test_a_server_that_counts_no_tokens_gives_no_totals(
    cases_directory: Path, finished: Finished
) -> None:
    log = read_eval_log(finished.log_file())
    for sample in log.samples or []:
        sample.model_usage = {}
    without = finished.out / "without.json"
    without.write_text(log.model_dump_json())
    assert command("export", without, "--out", finished.out / "b.json").exit_code == 0
    result = command("score", cases_directory / "key.json", finished.out / "b.json")
    assert result.exit_code == 0
    assert "tokens" not in result.stdout

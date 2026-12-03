"""The commands that ask a model to fill a week, with replies written in advance."""

import json
import shutil
from pathlib import Path
from typing import NamedTuple

import pytest
from typer.testing import Result

pytest.importorskip("inspect_ai")

from inspect_ai import Task
from inspect_ai.log import EvalLog, read_eval_log

from shiftproof.case_set import set_fingerprint
from shiftproof.roster.answers import read_rosters
from shiftproof.roster.judge import RosterFailure
from shiftproof.roster.key import RosterCase
from shiftproof.roster.summary import score_rosters
from shiftproof.runner import run
from shiftproof.runner.roster_prompt import task_text
from shiftproof.runner.roster_task import suite_c
from shiftproof.scoring.answers import RulesMode
from tests.builders import SOME_SET, rosters
from tests.scripted_model import reading_from
from tests.test_runner import command

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

MOCK = ("--model", "mockllm/model")
CASES = rosters(1, 1)
ID_OF_TEXT = {task_text(case.brief, RulesMode.GIVEN): case.id for case in CASES}


def reference(case: RosterCase, slots: int | None = None, **changes: object) -> str:
    entries = [each.model_dump() | changes for each in case.key.reference[:slots]]
    return json.dumps({"assignments": entries})


REPAIRED, UNREADABLE, UNLAWFUL = CASES
SCRIPT = {
    REPAIRED.id: [reference(REPAIRED, slots=-2), f"```\n{reference(REPAIRED)}\n```"],
    UNREADABLE.id: [reference(UNREADABLE, slots=5), "", "I give up."],
    UNLAWFUL.id: [reference(UNLAWFUL, unpaid_break_minutes=0)] * 3,
}
FAILURES = {
    UNREADABLE.id: RosterFailure.NO_ANSWER,
    UNLAWFUL.id: RosterFailure.UNLAWFUL,
}


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> None:
    ask = run.ask

    def ask_the_mock(task: Task, _: str, epochs: int, logs: Path) -> EvalLog:
        return ask(task, reading_from(SCRIPT, ID_OF_TEXT), epochs, logs)

    monkeypatch.setattr(run, "ask", ask_the_mock)


@pytest.fixture(scope="module")
def directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("rosters")
    built = command("roster", "build", "--seed", 1, "--copies", 1, "--out", path)
    assert built.exit_code == 0
    return path


class Finished(NamedTuple):
    result: Result
    out: Path

    def log_file(self) -> Path:
        (path,) = (self.out / "logs").iterdir()
        return path


@pytest.fixture
def finished(scripted: None, directory: Path, tmp_path: Path) -> Finished:
    out = tmp_path / "out"
    options = (*MOCK, "--epochs", 2, "--out", out)
    result = command("roster", "run", directory, *options)
    assert result.exit_code == 0, result.output
    return Finished(result, out)


def test_report_shows_the_first_and_the_final_attempt(
    finished: Finished, directory: Path
) -> None:
    text = finished.result.stdout
    head, _, rest = text.partition("all runs together")
    assert head.splitlines()[:4] == [
        "model: mockllm/model",
        "prompt v2, rules given, 2 epochs of 3 cases",
        "up to 3 attempts for each case",
        "3 cases, 2 runs",
    ]
    assert rest.splitlines()[1:5] == [
        "passed on the first attempt: 0% (0-56), 0 of 6",
        "passed on the final attempt: 33% (6-79), 2 of 6",
        "repaired: 2 of the 6 that failed at first",
        "mean number of attempts: 2.7",
    ]
    # One, two and three attempts at 1,000 more input tokens each.
    assert "\ntokens in run 2: 15,000 in, 400 out\n" in text
    answers = finished.out / "answers.json"
    scored = command("roster", "score", directory / "key.json", answers)
    assert (scored.stdout, scored.stderr) == (text, "")


def test_the_log_and_the_report_agree_on_every_case(finished: Finished) -> None:
    predictions = read_rosters((finished.out / "answers.json").read_bytes())
    failed = score_rosters(CASES, predictions).failed_cases
    in_report = {(each.run, each.key.id): each.failure for each in failed}
    assert in_report == {
        (epoch, case_id): failure
        for epoch in (1, 2)
        for case_id, failure in FAILURES.items()
    }

    samples = read_eval_log(finished.log_file()).samples or []
    assert len(samples) == 6
    for sample in samples:
        score = (sample.scores or {})["lawful_roster"]
        failure = in_report.get((sample.epoch, str(sample.id)))
        assert score.value == ("I" if failure else "C")
        assert score.metadata == {"failure": failure}
        assert score.answer == SCRIPT[str(sample.id)][-1]


def test_export_gives_the_same_file_without_the_model(
    finished: Finished, tmp_path: Path
) -> None:
    again = tmp_path / "again.json"
    result = command("roster", "export", finished.log_file(), "--out", again)
    assert (result.exit_code, result.output) == (0, "")
    assert again.read_bytes() == (finished.out / "answers.json").read_bytes()


def test_a_run_gives_three_attempts_unless_told_otherwise(
    directory: Path, tmp_path: Path
) -> None:
    default = command("roster", "run", directory, *MOCK, "--out", tmp_path / "a")
    assert "\nup to 3 attempts for each case\n" in default.stdout
    assert "\nmean number of attempts: 3.0\n" in default.stdout

    options = (*MOCK, "--attempts", 1, "--limit", 2, "--rules", "unspecified")
    single = command("roster", "run", directory, *options, "--out", tmp_path / "b")
    assert single.stdout.splitlines()[:5] == [
        "model: mockllm/model",
        "prompt v2, rules unspecified, 1 epoch of 2 cases",
        "up to 1 attempt for each case",
        "not asked and not scored: 1 case of the key",
        "2 cases, 1 run, with 95% intervals",
    ]
    assert "\nmean number of attempts: 1.0\n" in single.stdout


def test_nothing_from_the_key_or_the_environment_is_written(
    directory: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "marked-secret")
    marked = Path(shutil.copytree(directory, tmp_path / "set"))
    key = json.loads((marked / "key.json").read_text())
    for entry in key:
        for each in entry["reference"]:
            each["employee_id"] = f"marked-{each['employee_id']}"
    (marked / "key.json").write_text(json.dumps(key))

    out = tmp_path / "out"
    assert command("roster", "run", marked, *MOCK, "--out", out).exit_code == 0
    # Only the JSON of a score has the key in it, so the mark did reach the scoring.
    files = (marked / "key.json", out / "answers.json")
    assert "marked-e0" in command("roster", "score", *files, "--format", "json").stdout
    (log_file,) = (out / "logs").iterdir()
    written = [
        (out / "answers.json").read_text(),
        read_eval_log(log_file, resolve_attachments=True).model_dump_json(),
    ]
    assert sorted(path.name for path in out.iterdir()) == ["answers.json", "logs"]
    for text in written:
        assert "roster-003" in text
        words = ("marked-", '"band"', '"reference"', "loose", "tight")
        assert [word for word in words if word in text] == []


def test_answers_survive_a_key_that_cannot_be_read(
    directory: Path, tmp_path: Path
) -> None:
    changed = Path(shutil.copytree(directory, tmp_path / "set"))
    (changed / "key.json").unlink()
    out = tmp_path / "out"
    result = command("roster", "run", changed, *MOCK, "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert f"cannot read {changed / 'key.json'}" in result.stderr
    scored = command("roster", "score", directory / "key.json", out / "answers.json")
    assert scored.exit_code == 0


def test_run_refuses_a_directory_in_use(directory: Path, tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("mine")
    result = command("roster", "run", directory, *MOCK, "--out", tmp_path)
    assert (result.exit_code, result.stderr) == (2, f"{tmp_path} is not empty\n")
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_run_records_the_set_and_refuses_one_that_has_changed(
    directory: Path, tmp_path: Path
) -> None:
    options = (*MOCK, "--attempts", 1)
    command("roster", "run", directory, *options, "--out", tmp_path / "out")
    document = json.loads((tmp_path / "out" / "answers.json").read_bytes())
    assert document["meta"]["set"] == set_fingerprint(directory / "cases")

    changed = Path(shutil.copytree(directory, tmp_path / "set"))
    (changed / "cases" / "roster-003.json").unlink()
    result = command("roster", "run", changed, *options, "--out", tmp_path / "none")
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"the files in {changed / 'cases'} have changed ")
    assert not (tmp_path / "none").exists()


def test_run_refuses_a_set_without_cases(tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = command("roster", "run", tmp_path, *MOCK, "--out", out)
    assert result.exit_code == 2
    assert result.stderr == f"there are no cases in {tmp_path / 'cases'}\n"
    assert not out.exists()


def test_a_model_that_inspect_rejects_writes_nothing(
    directory: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    result = command("roster", "run", directory, "--model", "nobody/x", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith("Model API nobody of model")
    assert not out.exists()


def test_a_suite_does_not_export_a_log_of_another(tmp_path: Path) -> None:
    """All prompts are v1, so the answers would not show where they come from."""
    task = suite_c([UNREADABLE.brief], RulesMode.GIVEN, 1, SOME_SET)
    log = run.ask(task, reading_from(SCRIPT, ID_OF_TEXT), 1, tmp_path / "c").location
    for group, suite in (([], "suite_a"), (["cover"], "suite_b")):
        result = command(*group, "export", log, "--out", tmp_path / "answers.json")
        assert result.exit_code == 2
        assert result.stderr == f"{log} is a log of suite_c, not of {suite}\n"
    assert not (tmp_path / "answers.json").exists()


def test_readme_shows_the_start_of_a_real_mock_run(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    weeks = tmp_path / "open-weeks"
    command("roster", "build", "--seed", 1, "--copies", 3, "--out", weeks)
    options = (*MOCK, "--limit", 3, "--out", tmp_path / "out")
    report = command("roster", "run", weeks, *options).stdout
    _, _, after = readme.partition("this mock run of Suite C starts with:\n\n")
    lines = report.splitlines(keepends=True)
    assert after.startswith(f"```text\n{''.join(lines[:9])}```\n")

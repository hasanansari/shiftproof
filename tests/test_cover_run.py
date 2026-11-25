"""The commands that ask a model for cover, with replies written in advance."""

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
from shiftproof.cover.answers import read_decisions
from shiftproof.cover.key import read_cover_key
from shiftproof.cover.score import CoverFailure
from shiftproof.cover.summary import score_covers
from shiftproof.cover_report import render_cover_key
from shiftproof.runner import run
from tests.scripted_model import reading_from
from tests.test_cover_runner import CASES, ID_OF_TEXT, SCRIPT, ask_the_script
from tests.test_runner import command

pytestmark = pytest.mark.usefixtures("counted_without_the_network")

MOCK = ("--model", "mockllm/model")
FAILURES = {
    "cover-003": CoverFailure.WRONG_REFUSAL,
    "cover-004": CoverFailure.UNLAWFUL_COVER,
}


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> None:
    ask = run.ask

    def ask_the_mock(task: Task, _: str, epochs: int, logs: Path) -> EvalLog:
        return ask(task, reading_from(SCRIPT, ID_OF_TEXT), epochs, logs)

    monkeypatch.setattr(run, "ask", ask_the_mock)


@pytest.fixture(scope="module")
def directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("covers")
    built = command("cover", "build", "--seed", 1, "--copies", 1, "--out", path)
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
    result = command("cover", "run", directory, *options)
    assert result.exit_code == 0, result.output
    return Finished(result, out)


def test_report_shows_the_first_and_the_final_attempt(
    finished: Finished, directory: Path
) -> None:
    text = finished.result.stdout
    head, _, rest = text.partition("all runs together")
    assert head.splitlines()[:4] == [
        "model: mockllm/model",
        "prompt v1, rules given, 2 epochs of 4 cases",
        "up to 3 attempts for each case",
        "4 cases, 2 runs",
    ]
    assert rest.splitlines()[1:5] == [
        "passed on the first attempt: 0% (0-49), 0 of 8",
        "passed on the final attempt: 50% (15-85), 4 of 8",
        "repaired: 4 of the 8 that failed at first",
        "mean number of attempts: 2.2",
    ]
    assert "\ntokens in run 2: 16,000 in, 450 out\n" in text
    answers = finished.out / "answers.json"
    assert command("cover", "score", directory / "key.json", answers).stdout == text


def test_the_log_and_the_report_agree_on_every_case(finished: Finished) -> None:
    key = read_cover_key(render_cover_key(CASES).encode())
    predictions = read_decisions((finished.out / "answers.json").read_bytes())
    failed = score_covers(key, predictions).failed_cases
    in_report = {(each.run, each.key.id): each.failure for each in failed}
    assert in_report == {
        (epoch, case_id): failure
        for epoch in (1, 2)
        for case_id, failure in FAILURES.items()
    }

    samples = read_eval_log(finished.log_file()).samples or []
    assert len(samples) == 8
    for sample in samples:
        score = (sample.scores or {})["lawful_cover"]
        failure = in_report.get((sample.epoch, str(sample.id)))
        assert score.value == ("I" if failure else "C")
        assert score.metadata == {"failure": failure}
        assert score.answer == SCRIPT[str(sample.id)][-1]


def test_export_gives_the_same_file_without_the_model(
    finished: Finished, tmp_path: Path
) -> None:
    again = tmp_path / "again.json"
    result = command("cover", "export", finished.log_file(), "--out", again)
    assert (result.exit_code, result.output) == (0, "")
    assert again.read_bytes() == (finished.out / "answers.json").read_bytes()


def test_a_run_gives_three_attempts_unless_told_otherwise(
    directory: Path, tmp_path: Path
) -> None:
    default = command("cover", "run", directory, *MOCK, "--out", tmp_path / "a")
    assert "\nup to 3 attempts for each case\n" in default.stdout
    assert "\nmean number of attempts: 3.0\n" in default.stdout

    options = (*MOCK, "--attempts", 1, "--limit", 2, "--rules", "unspecified")
    single = command("cover", "run", directory, *options, "--out", tmp_path / "b")
    assert single.stdout.splitlines()[:5] == [
        "model: mockllm/model",
        "prompt v1, rules unspecified, 1 epoch of 2 cases",
        "up to 1 attempt for each case",
        "not asked and not scored: 2 cases of the key",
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
        for each in entry["feasible"]:
            each["employee_id"] = f"marked-{each['employee_id']}"
    (marked / "key.json").write_text(json.dumps(key))

    out = tmp_path / "out"
    result = command("cover", "run", marked, *MOCK, "--out", out)
    # The report is where the key may be seen, so the mark did reach the scoring.
    assert "marked-e03" in result.stdout
    (log_file,) = (out / "logs").iterdir()
    written = [
        (out / "answers.json").read_text(),
        read_eval_log(log_file, resolve_attachments=True).model_dump_json(),
    ]
    assert sorted(path.name for path in out.iterdir()) == ["answers.json", "logs"]
    for text in written:
        assert "cover-004" in text
        words = ("marked-", '"bucket"', '"feasible"', '"blocked"', '"overlap"')
        assert [word for word in words if word in text] == []


def test_answers_survive_a_key_that_cannot_be_read(
    directory: Path, tmp_path: Path
) -> None:
    changed = Path(shutil.copytree(directory, tmp_path / "set"))
    (changed / "key.json").unlink()
    out = tmp_path / "out"
    result = command("cover", "run", changed, *MOCK, "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert f"cannot read {changed / 'key.json'}" in result.stderr
    scored = command("cover", "score", directory / "key.json", out / "answers.json")
    assert scored.exit_code == 0


def test_run_refuses_a_directory_in_use(directory: Path, tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("mine")
    result = command("cover", "run", directory, *MOCK, "--out", tmp_path)
    assert (result.exit_code, result.stderr) == (2, f"{tmp_path} is not empty\n")
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_run_records_the_set_and_refuses_one_that_has_changed(
    directory: Path, tmp_path: Path
) -> None:
    options = (*MOCK, "--attempts", 1)
    command("cover", "run", directory, *options, "--out", tmp_path / "out")
    document = json.loads((tmp_path / "out" / "answers.json").read_bytes())
    assert document["meta"]["set"] == set_fingerprint(directory / "cases")

    changed = Path(shutil.copytree(directory, tmp_path / "set"))
    (changed / "cases" / "cover-004.json").unlink()
    result = command("cover", "run", changed, *options, "--out", tmp_path / "none")
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"the files in {changed / 'cases'} have changed ")
    assert not (tmp_path / "none").exists()


def test_run_refuses_a_set_without_cases(tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = command("cover", "run", tmp_path, *MOCK, "--out", out)
    assert result.exit_code == 2
    assert result.stderr == f"there are no cases in {tmp_path / 'cases'}\n"
    assert not out.exists()


def test_a_model_that_inspect_rejects_writes_nothing(
    directory: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    result = command("cover", "run", directory, "--model", "nobody/x", "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith("Model API nobody of model")
    assert not out.exists()


def test_neither_suite_exports_a_log_of_the_other(tmp_path: Path) -> None:
    """Both prompts are v1, so the answers would not show where they come from."""
    of_covers = ask_the_script(SCRIPT, 3, tmp_path / "b").location
    result = command("export", of_covers, "--out", tmp_path / "a.json")
    assert result.exit_code == 2
    assert result.stderr == f"{of_covers} is a log of suite_b, not of suite_a\n"

    command("cases", "--seed", 1, "--copies", 1, "--out", tmp_path / "set")
    command("run", tmp_path / "set", *MOCK, "--limit", 1, "--out", tmp_path / "a")
    (of_rotas,) = (tmp_path / "a" / "logs").iterdir()
    result = command("cover", "export", of_rotas, "--out", tmp_path / "b.json")
    assert result.exit_code == 2
    assert result.stderr == f"{of_rotas} is a log of suite_a, not of suite_b\n"
    assert not list(tmp_path.glob("*.json"))


def test_readme_shows_the_start_of_a_real_mock_run(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    suite = tmp_path / "sick-calls"
    command("cover", "build", "--seed", 1, "--copies", 3, "--out", suite)
    options = (*MOCK, "--limit", 3, "--out", tmp_path / "out")
    report = command("cover", "run", suite, *options).stdout
    _, _, after = readme.partition("this mock run of Suite B starts with:\n\n")
    lines = report.splitlines(keepends=True)
    assert after.startswith(f"```text\n{''.join(lines[:9])}```\n")

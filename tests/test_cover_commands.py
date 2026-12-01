"""The commands `cover build`, `cover score` and `cover baselines`."""

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest
from typer.testing import CliRunner, Result

from shiftproof.cli import app
from shiftproof.cover.answers import read_decisions
from shiftproof.cover.key import Bucket, read_cover_key
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import CoverReport, score_covers
from shiftproof.cover_report import render_situation
from tests.builders import covers
from tests.test_cover_baselines import MEASURED
from tests.test_cover_scoring import (
    KEY,
    NOBODY,
    REFUSAL,
    RUN,
    SOMEONE,
    answers,
    document,
    giving,
    key_of,
)

GOLDEN = Path(__file__).parent / "golden"


@pytest.fixture(scope="module", autouse=True)
def shared_sets() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("shiftproof.cover_cli.build_covers", covers)
        yield


def build(options: str, out: Path) -> Result:
    arguments = ["cover", "build", *options.split(), "--out", str(out)]
    return CliRunner().invoke(app, arguments)


# CI runs this on every supported Python version, so it fails if one of them builds
# other cases from the same seed.
def test_command_writes_the_golden_key(tmp_path: Path) -> None:
    result = build("--seed 1 --copies 1", tmp_path)
    assert result.exit_code == 0
    assert result.stdout == "4 cases: 1 none, 1 one, 1 few, 1 many\n"
    assert (tmp_path / "key.json").read_bytes() == (
        GOLDEN / "cover_seed_1_key.json"
    ).read_bytes()


def test_command_writes_a_file_for_every_case(tmp_path: Path) -> None:
    out = tmp_path / "new" / "set"
    assert build("--seed 2 --copies 1", out).exit_code == 0
    assert {path.name for path in out.iterdir()} == {
        "cases",
        "key.json",
        "manifest.json",
    }

    cases = covers(2, 1)
    written = {path.name: path.read_text("utf-8") for path in out.glob("cases/*")}
    assert written == {
        f"{case.key.id}.json": render_situation(case.situation) for case in cases
    }
    # What was written reads back as what was built.
    for case in cases:
        text = written[f"{case.key.id}.json"]
        assert Situation.model_validate_json(text) == case.situation
    key = read_cover_key((out / "key.json").read_bytes())
    assert key == tuple(case.key for case in cases)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_files_for_an_agent_hold_nothing_from_the_key(
    seed: int, tmp_path: Path
) -> None:
    build(f"--seed {seed} --copies 2", tmp_path)
    paths = sorted((tmp_path / "cases").iterdir())
    ids = [f"cover-{number:03}" for number in range(1, 9)]
    assert [path.name for path in paths] == [f"{each}.json" for each in ids]

    texts = [path.read_text("utf-8") for path in paths]
    documents = [json.loads(text) for text in texts]
    assert [each["rota"]["id"] for each in documents] == ids
    assert {(*each,) for each in documents} == {("sick_employee_id", "vacancy", "rota")}
    assert {(*each["vacancy"],) for each in documents} == {("start", "end")}
    names = re.compile(r"\b(none|one|few|many|bucket|feasible|blocked|overlap)\b")
    assert not any(names.search(text) for text in texts)


def test_times_in_a_case_keep_their_local_offset(tmp_path: Path) -> None:
    build("--seed 1 --copies 1", tmp_path)
    text = (tmp_path / "cases" / "cover-001.json").read_text("utf-8")
    assert "+00:00" in text
    assert "Z" not in text


def test_directory_with_something_in_it_is_refused(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").touch()
    result = build("--seed 1 --copies 1", tmp_path)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{tmp_path} is not empty\n"
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_file_in_place_of_the_directory_is_refused(tmp_path: Path) -> None:
    in_the_way = tmp_path / "set"
    in_the_way.touch()
    result = build("--seed 1 --copies 1", in_the_way)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot write {in_the_way}: Not a directory\n"


@pytest.mark.parametrize("options", ["--seed -1 --copies 1", "--seed 1 --copies 0"])
def test_impossible_numbers_are_refused(options: str, tmp_path: Path) -> None:
    result = build(options, tmp_path / "set")
    assert (result.exit_code, result.stdout) == (2, "")
    assert "is not in the range" in result.stderr
    assert not (tmp_path / "set").exists()


class Files(NamedTuple):
    key: Path
    answers: Path


@pytest.fixture
def files(tmp_path: Path) -> Files:
    files = Files(tmp_path / "key.json", tmp_path / "answers.json")
    files.key.write_bytes(document(KEY))
    files.answers.write_bytes(answers(RUN | {"cover-999": REFUSAL}))
    return files


def run_score(files: Files, *options: str) -> Result:
    return CliRunner().invoke(app, ["cover", "score", *map(str, files), *options])


def test_score_prints_the_golden_text(files: Files) -> None:
    result = run_score(files)
    assert result.exit_code == 0
    assert result.stdout == (GOLDEN / "cover_score.txt").read_text(encoding="utf-8")


def test_score_as_json_is_the_whole_report(files: Files) -> None:
    result = run_score(files, "--format", "json")
    assert result.exit_code == 0
    report = score_covers(key_of(KEY), read_decisions(files.answers.read_bytes()))
    assert CoverReport.model_validate_json(result.stdout) == report
    assert len(json.loads(result.stdout)["failed_cases"]) == 11


def test_report_uses_the_details_that_suite_a_has_too(files: Files) -> None:
    meta = {
        "model": "maker/name",
        "prompt_version": "v1",
        "rules": "given",
        "epochs": 1,
        "cases": 2,
    }
    run = {"tokens": {"input": 900, "output": 60}, "cases": {"blocked": REFUSAL}}
    files.answers.write_text(json.dumps({"meta": meta, "runs": [run]}))
    lines = run_score(files).stdout.splitlines()
    assert lines[:4] == [
        "model: maker/name",
        "prompt v1, rules given, 1 epoch of 2 cases",
        "not asked and not scored: 11 cases of the key",
        "2 cases, 1 run, with 95% intervals",
    ]
    assert "tokens per passing case: n/a, no case passed" in lines


def test_text_for_a_set_that_nobody_can_cover(files: Files) -> None:
    files.key.write_bytes(document({"a": NOBODY}))
    files.answers.write_bytes(answers({"a": REFUSAL}, {"a": giving("tired")}))
    text = run_score(files).stdout
    assert "\nrun 1: passed 100%, unlawful cover rate 0%, wrong refusal rate n/a" in (
        text
    )
    assert "\nwrong refusal rate: n/a\n" in text
    assert "\npass^1 50%, pass^2 0%\n" in text


def test_text_gives_the_reason_why_an_answer_could_not_be_read(files: Files) -> None:
    files.key.write_bytes(document({"a": SOMEONE}))
    files.answers.write_bytes(answers({"a": giving("able", 61)}))
    assert run_score(files).stdout.splitlines()[-1] == (
        "  no answer: cover.unpaid_break_minutes: "
        "Input should be less than or equal to 60"
    )


def test_what_an_agent_wrote_cannot_start_a_line_of_the_report(files: Files) -> None:
    files.key.write_bytes(document({"a": SOMEONE, "b": SOMEONE}))
    chosen = giving("nobody\nfailures: none") | {"explanation": "free\nall day"}
    refused = REFUSAL | {"explanation": "everyone\nworks"}
    files.answers.write_bytes(answers({"a": chosen, "b": refused}))
    lines = run_score(files).stdout.splitlines()
    said = [line for line in lines if line.startswith("  answered")]
    assert said == [
        "  answered: nobody failures: none (break 30) 'free\\nall day'",
        "  answered: nobody 'everyone\\nworks'",
    ]


@pytest.mark.parametrize("missing", ["key", "answers"])
def test_score_refuses_a_missing_file(files: Files, missing: str) -> None:
    path: Path = getattr(files, missing)
    path.unlink()
    result = run_score(files)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot read {path}: No such file or directory\n"


def test_score_refuses_a_key_of_the_other_suite(files: Files) -> None:
    files.key.write_bytes((GOLDEN / "cases_seed_1_key.json").read_bytes())
    result = run_score(files)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{files.key} is not valid\n0.bucket: Field")


def run_command(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["cover", *map(str, arguments)])


@pytest.fixture(scope="module")
def directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("covers")
    result = run_command("build", "--seed", 1, "--copies", 3, "--out", directory)
    assert result.exit_code == 0
    return directory


@pytest.fixture
def damaged(directory: Path, tmp_path: Path) -> Path:
    """A copy that a test may change."""
    return Path(shutil.copytree(directory, tmp_path / "set"))


@pytest.fixture(scope="module")
def table(directory: Path) -> str:
    result = run_command("baselines", directory)
    assert result.exit_code == 0
    return result.stdout


def test_baselines_marks_the_probe_and_the_solver(table: str) -> None:
    heading, _, _, *rows, _, probe_note, solver_note = table.splitlines()
    assert heading == "12 cases, 3 none, 3 one, 3 few, 3 many, with 95% intervals"
    assert [row.split()[0] for row in rows] == [
        "refuse_all",
        "random_cover",
        "first_free",
        "least_loaded",
        "short_vacancy*",
        "solver+",
    ]
    assert probe_note.startswith("* a probe")
    assert solver_note.startswith("+ the solver that made the key")


def test_baselines_as_json_has_the_measured_numbers(directory: Path) -> None:
    result = run_command("baselines", directory, "--format", "json")
    assert result.exit_code == 0
    comparison = json.loads(result.stdout)
    assert comparison["buckets"] == dict.fromkeys(Bucket, 3)
    for method in comparison["methods"]:
        assert method["scores"]["passed"]["count"] == MEASURED[method["name"]].passed
        assert len(method["pass_hat_k"]) == method["runs"]


def test_baselines_refuses_a_set_with_a_case_missing(damaged: Path) -> None:
    (damaged / "cases" / "cover-007.json").unlink()
    result = run_command("baselines", damaged)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"the cases in {damaged} are not the ones in its key\n"


def test_baselines_names_a_case_that_does_not_validate(damaged: Path) -> None:
    broken = damaged / "cases" / "cover-007.json"
    broken.write_text("{}")
    result = run_command("baselines", damaged)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{broken} is not valid\nsick_employee_id: Field")


def test_readme_shows_the_real_table(table: str) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    assert "cover build --seed 1 --copies 3 --out sick-calls\n" in readme
    assert f"`baselines` prints:\n\n```text\n{table}```\n" in readme

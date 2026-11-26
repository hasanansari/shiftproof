"""What someone sees who has not installed the eval extra."""

import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from shiftproof.cli import app

DRY_RUN = ("--model", "maker/name", "--dry-run")


def command(*arguments: object) -> Result:
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


@pytest.fixture(autouse=True)
def without_inspect(monkeypatch: pytest.MonkeyPatch) -> None:
    # What another test has loaded would still be found.
    prefixes = ("shiftproof.runner.", "inspect_ai.")
    for name in [name for name in sys.modules if name.startswith(prefixes)]:
        monkeypatch.delitem(sys.modules, name)
    # None makes the import fail as it does for a package that is not there.
    monkeypatch.setitem(sys.modules, "inspect_ai", None)


def meta_of(set_directory: Path) -> dict[str, object]:
    manifest = json.loads((set_directory / "manifest.json").read_text())
    return {
        "model": "maker/name",
        "prompt_version": "v1",
        "rules": "given",
        "epochs": 1,
        "cases": manifest["cases"],
        "set": manifest["fingerprint"],
    }


@pytest.fixture
def cases_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "set"
    written = command("cases", "--seed", 1, "--copies", 1, "--out", directory)
    assert written.exit_code == 0
    return directory


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(["run", "set", "--model", "mockllm/model"], id="run"),
        pytest.param(["export", "some.eval"], id="export"),
        pytest.param(["cover", "run", "set", "--model", "a/b"], id="cover run"),
        pytest.param(["cover", "export", "some.eval"], id="cover export"),
        pytest.param(["roster", "run", "set", "--model", "a/b"], id="roster run"),
        pytest.param(["roster", "export", "some.eval"], id="roster export"),
    ],
)
def test_a_command_that_needs_inspect_says_how_to_install_it(
    arguments: list[str], tmp_path: Path
) -> None:
    out = tmp_path / "out"
    result = command(*arguments, "--out", out)
    assert (result.exit_code, result.stdout) == (2, "")
    (line,) = result.stderr.splitlines()
    assert "inspect_ai" in line
    assert line.endswith("uv sync --extra eval")
    assert not out.exists()


def test_the_other_commands_of_suite_a_work_without_it(cases_directory: Path) -> None:
    rota = cases_directory / "rotas" / "case-002.json"
    assert command("check", rota).exit_code == 1

    answers = cases_directory / "answers.json"
    answers.write_text(json.dumps({"runs": [{"cases": {"case-001": {"claims": []}}}]}))
    scored = command("score", cases_directory / "key.json", answers)
    assert scored.exit_code == 0
    assert "\nexact: 9% (2-38), 1 of 11\n" in scored.stdout

    assert command("baselines", cases_directory).exit_code == 0
    assert command("run", cases_directory, *DRY_RUN).exit_code == 0


def test_the_other_commands_of_suite_b_work_without_it(tmp_path: Path) -> None:
    directory = tmp_path / "covers"
    built = command("cover", "build", "--seed", 1, "--copies", 1, "--out", directory)
    assert built.exit_code == 0

    answers = tmp_path / "answers.json"
    answers.write_text(
        json.dumps({"runs": [{"cases": {"cover-001": {"cover": None}}}]})
    )
    scored = command("cover", "score", directory / "key.json", answers)
    assert scored.exit_code == 0, scored.output
    assert "\npassed: 25% (5-70), 1 of 4\n" in scored.stdout

    assert command("cover", "baselines", directory).exit_code == 0
    assert command("cover", "run", directory, *DRY_RUN).exit_code == 0


def only_the_first_week_filled(directory: Path) -> Path:
    first, *_ = json.loads((directory / "key.json").read_text())
    run = {"cases": {first["id"]: {"assignments": first["reference"]}}}
    answers = directory / "answers.json"
    answers.write_text(json.dumps({"meta": meta_of(directory), "runs": [run]}))
    return answers


def test_the_other_commands_of_suite_c_work_without_it(tmp_path: Path) -> None:
    directory = tmp_path / "rosters"
    built = command("roster", "build", "--seed", 1, "--copies", 1, "--out", directory)
    assert built.exit_code == 0

    key, answers = directory / "key.json", only_the_first_week_filled(directory)
    scored = command("roster", "score", key, answers)
    assert scored.exit_code == 0, scored.output
    assert "\npassed: 33% (6-79), 1 of 3\n" in scored.stdout

    compared = command("roster", "compare", key, answers, answers)
    assert compared.exit_code == 0, compared.output
    assert compared.stdout.endswith("\nno clear difference\n")

    assert command("roster", "baselines", directory).exit_code == 0
    assert command("roster", "run", directory, *DRY_RUN).exit_code == 0


def test_the_commands_for_results_work_without_it(
    cases_directory: Path, tmp_path: Path
) -> None:
    meta = meta_of(cases_directory)
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps({"meta": meta, "runs": [{"cases": {}}]}))
    where = ("--results-dir", tmp_path / "results")
    assert command("results", "add", cases_directory, answers, *where).exit_code == 0
    assert command("results", "verify", *where).exit_code == 0
    assert command("results", "table", *where).exit_code == 0

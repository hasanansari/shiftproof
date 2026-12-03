"""The commands `roster build`, `roster score` and `roster baselines`."""

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from shiftproof.case_set import set_fingerprint
from shiftproof.cli import app
from shiftproof.roster.answers import read_rosters
from shiftproof.roster.brief import Brief
from shiftproof.roster.key import Band, read_roster_key
from shiftproof.roster.summary import RosterReport, score_rosters
from shiftproof.roster_report import render_brief
from tests.builders import rosters
from tests.test_roster_methods import MEASURED

GOLDEN = Path(__file__).parent / "golden"


@pytest.fixture(scope="module", autouse=True)
def shared_sets() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("shiftproof.roster_cli.build_rosters", rosters)
        yield


def run_command(*arguments: object) -> Result:
    return CliRunner().invoke(app, ["roster", *map(str, arguments)])


def build(options: str, out: Path) -> Result:
    return run_command("build", *options.split(), "--out", out)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("rosters") / "new" / "set"
    result = build("--seed 1 --copies 3", directory)
    assert result.exit_code == 0
    assert result.stdout == "9 cases: 3 loose, 3 normal, 3 tight\n"
    return directory


@pytest.fixture
def directory(built: Path, tmp_path: Path) -> Path:
    """A copy that a test may change."""
    return Path(shutil.copytree(built, tmp_path / "set"))


# CI runs this on every supported Python version, so it fails if one of them builds
# other cases from the same seed.
def test_build_writes_the_golden_key(tmp_path: Path) -> None:
    assert build("--seed 1 --copies 1", tmp_path).exit_code == 0
    golden = GOLDEN / "roster_seed_1_key.json"
    assert (tmp_path / "key.json").read_bytes() == golden.read_bytes()


def test_build_writes_a_file_for_every_case(built: Path) -> None:
    assert {path.name for path in built.iterdir()} == {
        "cases",
        "key.json",
        "manifest.json",
    }
    cases = rosters(1, 3)
    written = {path.name: path.read_text("utf-8") for path in built.glob("cases/*")}
    assert written == {f"{case.id}.json": render_brief(case.brief) for case in cases}
    # What was written reads back as what was built.
    for case in cases:
        assert Brief.model_validate_json(written[f"{case.id}.json"]) == case.brief
    key = read_roster_key((built / "key.json").read_bytes())
    assert key == tuple(case.key for case in cases)


def test_manifest_names_the_suite_and_the_case_files(built: Path) -> None:
    manifest = json.loads((built / "manifest.json").read_text("utf-8"))
    del manifest["generator"]
    assert manifest == {
        "suite": "c",
        "seed": 1,
        "copies": 3,
        "cases": 9,
        "fingerprint": set_fingerprint(built / "cases"),
    }


def test_files_for_an_agent_hold_nothing_from_the_key(built: Path) -> None:
    texts = [path.read_text("utf-8") for path in sorted((built / "cases").iterdir())]
    documents = [json.loads(text) for text in texts]
    fields = ("id", "timezone", "period", "employees", "slots")
    assert {(*each,) for each in documents} == {fields}
    slots = [slot for each in documents for slot in each["slots"]]
    assert {(*slot,) for slot in slots} == {("id", "start", "end")}
    names = re.compile(r"loose|normal|tight|band|reference|unpaid|break|assign")
    assert not any(names.search(text) for text in texts)
    # Local times keep their offset, which Pydantic would write as Z.
    assert all(slot["start"].endswith("+00:00") for slot in slots)


def test_build_refuses_a_directory_with_something_in_it(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").touch()
    result = build("--seed 1 --copies 1", tmp_path)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{tmp_path} is not empty\n"
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_build_refuses_a_file_in_place_of_the_directory(tmp_path: Path) -> None:
    in_the_way = tmp_path / "set"
    in_the_way.touch()
    result = build("--seed 1 --copies 1", in_the_way)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot write {in_the_way}: Not a directory\n"


@pytest.mark.parametrize("options", ["--seed -1 --copies 1", "--seed 1 --copies 0"])
def test_build_refuses_impossible_numbers(options: str, tmp_path: Path) -> None:
    result = build(options, tmp_path / "set")
    assert (result.exit_code, result.stdout) == (2, "")
    assert "is not in the range" in result.stderr
    assert not (tmp_path / "set").exists()


def spoiled(key: bytes) -> dict[str, object]:
    """Every kind of failure, one right answer, and one to a case that is not there."""
    given = {entry["id"]: entry["reference"] for entry in json.loads(key)}
    given["roster-001"][2]["unpaid_break_minutes"] = "30"
    given["roster-002"][4]["slot"] = "s77\nfailures: none"
    given["roster-003"].append(given["roster-003"][0])
    given["roster-004"][1]["employee_id"] = given["roster-004"][0]["employee_id"]
    for assignment in given["roster-005"][:6]:
        assignment["unpaid_break_minutes"] = 0
    del given["roster-006"][-3:]
    given["roster-007"][0]["employee_id"] = "e99"
    del given["roster-008"]
    run = {name: {"assignments": entries} for name, entries in given.items()}
    return {**run, "roster-010": {}}


@pytest.fixture
def answers(directory: Path) -> Path:
    meta = {
        "model": "maker/name",
        "prompt_version": "v1",
        "rules": "given",
        "epochs": 1,
        "cases": 9,
        "settings": {},
        "max_connections": None,
        "set": set_fingerprint(directory / "cases"),
    }
    run = {
        "tokens": {"input": 27000, "output": 9000},
        "cases": spoiled((directory / "key.json").read_bytes()),
    }
    path = directory.parent / "answers.json"
    path.write_text(json.dumps({"meta": meta, "runs": [run]}), encoding="utf-8")
    return path


def test_score_prints_the_golden_text(directory: Path, answers: Path) -> None:
    result = run_command("score", directory / "key.json", answers)
    assert (result.exit_code, result.stderr) == (0, "")
    golden = GOLDEN / "roster_score.txt"
    assert result.stdout == golden.read_text(encoding="utf-8")


def test_score_as_json_is_the_whole_report(directory: Path, answers: Path) -> None:
    key = directory / "key.json"
    result = run_command("score", key, answers, "--format", "json")
    assert result.exit_code == 0
    report = score_rosters(rosters(1, 3), read_rosters(answers.read_bytes()))
    assert RosterReport.model_validate_json(result.stdout) == report


def test_score_shows_every_run(directory: Path, answers: Path) -> None:
    document = json.loads(answers.read_text())
    document["meta"]["epochs"] = 2
    document["runs"] *= 2
    answers.write_text(json.dumps(document))
    lines = run_command("score", directory / "key.json", answers).stdout.splitlines()
    assert lines[2:5] == [
        "9 cases, 2 runs",
        "run 1: passed 11%, lawful 22%, coverage 74.3%",
        "run 2: passed 11%, lawful 22%, coverage 74.3%",
    ]


def test_score_refuses_cases_that_were_changed(directory: Path, answers: Path) -> None:
    """The slots are read from these files, so an edit could turn a fail into a pass."""
    case = directory / "cases" / "roster-001.json"
    fingerprint = set_fingerprint(directory / "cases")
    case.write_text(case.read_text().replace("1990-01-01", "1991-01-01"))
    result = run_command("score", directory / "key.json", answers)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        f"the files in {directory / 'cases'} have changed since they were written: "
        f"their fingerprint is {set_fingerprint(directory / 'cases')[:12]}, "
        f"and the set of the key has {fingerprint[:12]}\n"
    )


def test_score_needs_the_cases_next_to_the_key(directory: Path, answers: Path) -> None:
    alone = directory.parent / "key.json"
    shutil.copy(directory / "key.json", alone)
    result = run_command("score", alone, answers)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        f"the cases in {directory.parent} are not the ones in its key\n"
    )


@pytest.mark.parametrize("missing", ["key", "answers"])
def test_score_refuses_a_missing_file(
    missing: str, directory: Path, answers: Path
) -> None:
    files = {"key": directory / "key.json", "answers": answers}
    files[missing].unlink()
    result = run_command("score", *files.values())
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot read {files[missing]}: No such file or directory\n"


@pytest.fixture(scope="module")
def table(built: Path) -> str:
    result = run_command("baselines", built)
    assert result.exit_code == 0
    return result.stdout


def test_baselines_prints_the_golden_table(table: str) -> None:
    assert table == (GOLDEN / "roster_baselines.txt").read_text(encoding="utf-8")


def test_readme_shows_the_real_output(table: str, tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    counts = build("--seed 1 --copies 3", tmp_path).stdout
    assert "roster build --seed 1 --copies 3 --out open-weeks\n" in readme
    assert f"and prints:\n\n```text\n{counts}```\n" in readme
    assert f"`baselines` prints:\n\n```text\n{table}```\n" in readme


def test_baselines_as_json_has_the_measured_numbers(built: Path) -> None:
    result = run_command("baselines", built, "--format", "json")
    assert result.exit_code == 0
    comparison = json.loads(result.stdout)
    assert comparison["bands"] == dict.fromkeys(Band, 3)
    for method in comparison["methods"]:
        passed = method["scores"]["total"]["passed"]["count"]
        assert passed == MEASURED[method["name"]].passed
        assert len(method["pass_hat_k"]) == method["runs"]


def test_baselines_refuses_a_set_with_a_case_missing(directory: Path) -> None:
    (directory / "cases" / "roster-007.json").unlink()
    result = run_command("baselines", directory)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"the cases in {directory} are not the ones in its key\n"


def test_baselines_names_a_case_that_does_not_validate(directory: Path) -> None:
    broken = directory / "cases" / "roster-007.json"
    broken.write_text("{}")
    result = run_command("baselines", directory)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{broken} is not valid\nid: Field required")

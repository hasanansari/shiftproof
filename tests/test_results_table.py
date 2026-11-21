"""The Markdown tables of stored results, with the baselines of each set below them."""

import json
from pathlib import Path

import pytest
from typer.testing import Result

from tests.built_sets import BuiltSets, command

GOLDEN = Path(__file__).parent / "golden"
ONLY_SUITE_A = pytest.mark.parametrize("sets_built_once", ["suite a"], indirect=True)
ONLY_SUITE_B = pytest.mark.parametrize("sets_built_once", ["suite b"], indirect=True)
NO_RESULTS = "No results have been added yet.\n"


@pytest.fixture
def results(tmp_path: Path) -> Path:
    return tmp_path / "results"


def add(sets: BuiltSets, results: Path, *answers: Path) -> None:
    for file in answers:
        added = command("results", "add", sets.first, file, "--results-dir", results)
        assert added.exit_code == 0, added.output


def with_tokens(answers: Path, *tokens: tuple[int, int]) -> Path:
    document = json.loads(answers.read_text())
    for run, (given, written) in zip(document["runs"], tokens, strict=True):
        run["tokens"] = {"input": given, "output": written}
    answers.write_text(json.dumps(document))
    return answers


def table(results: Path) -> Result:
    return command("results", "table", "--results-dir", results)


def printed(results: Path) -> str:
    result = table(results)
    assert (result.exit_code, result.stderr) == (0, "")
    return result.stdout


def names(text: str) -> list[str]:
    _, _, _, *rows = (line for line in text.splitlines() if line)
    return [row.split(" | ")[0].removeprefix("| ") for row in rows]


@ONLY_SUITE_A
def test_table_of_suite_a(sets: BuiltSets, results: Path) -> None:
    twice = sets.answers("twice", "+++++++++--", "++++++---..")
    unspecified = {"model": "maker/twice", "rules": "unspecified"}
    add(
        sets,
        results,
        sets.answers("by-name", "+----------", changes=unspecified),
        with_tokens(twice, (50_000, 1_000), (50_002, 2_000)),
        sets.answers("limited", "+++"),
    )
    expected = (GOLDEN / "results_a.md").read_text(encoding="utf-8")
    assert printed(results) == expected


@ONLY_SUITE_B
def test_table_of_suite_b(sets: BuiltSets, results: Path) -> None:
    repaired = sets.tried_twice("repaired", first="+---", final="+++-")
    without_attempts = sets.answers("without-attempts", "+++-")
    add(sets, results, with_tokens(repaired, (9_000, 600)), without_attempts)
    expected = (GOLDEN / "results_b.md").read_text(encoding="utf-8")
    assert printed(results) == expected


@ONLY_SUITE_A
def test_the_order_does_not_depend_on_when_a_result_was_added(
    sets: BuiltSets, tmp_path: Path
) -> None:
    origins = [
        {"model": "maker/a", "rules": "unspecified"},
        {"model": "maker/a-b"},
        {"model": "maker/a", "prompt_version": "v2"},
        {"model": "maker/a"},
    ]
    files = [
        sets.answers(str(number), "+++", changes=origin)
        for number, origin in enumerate(origins)
    ]
    forwards, backwards = tmp_path / "forwards", tmp_path / "backwards"
    add(sets, forwards, *files)
    add(sets, backwards, *reversed(files))
    assert printed(forwards) == printed(backwards)
    rows = [row.split(", 3 of 11")[0] for row in names(printed(forwards))]
    assert rows[:4] == [
        "maker/a, prompt v1",
        "maker/a, prompt v2",
        "maker/a, prompt v1",
        "maker/a-b, prompt v1",
    ]


def test_every_method_without_a_model_is_marked(sets: BuiltSets, results: Path) -> None:
    add(sets, results, sets.answers("name", sets.everywhere("+")))
    model, *methods = names(printed(results))
    assert model == "maker/name, prompt v1"
    baselines = command(*sets.suite.group, "baselines", sets.first).stdout
    _, *rows = baselines.split("\n\n")[1].splitlines()
    marks = {"*": "probe", "+": "made the key"}
    assert methods == [
        f"{name.rstrip('*+')} ({marks.get(name[-1], 'baseline')})"
        for name in (row.split()[0] for row in rows)
    ]


@ONLY_SUITE_A
def test_a_name_cannot_break_the_table(sets: BuiltSets, results: Path) -> None:
    model = "a|b\n<!-- results:end -->"
    add(sets, results, sets.answers("name", "+" * 11, changes={"model": model}))
    text = printed(results)
    assert "| a\\|b &lt;!-- results:end --&gt;, prompt v1 | given | 1 | 100% " in text
    assert "<!--" not in text


@ONLY_SUITE_A
def test_results_that_do_not_verify_get_no_table(
    sets: BuiltSets, results: Path
) -> None:
    add(sets, results, sets.answers("name", sets.everywhere("+")))
    (manifest,) = results.rglob("manifest.json")
    manifest.write_text(manifest.read_text().replace('"seed": 1', '"seed": 2'))
    problems = command("results", "verify", "--results-dir", results).stdout
    result = table(results)
    assert (result.exit_code, result.stdout, result.stderr) == (2, "", problems)


@ONLY_SUITE_A
def test_a_set_without_results_is_left_out(sets: BuiltSets, results: Path) -> None:
    """Its table would hold nothing but baselines."""
    add(sets, results, sets.answers("name", sets.everywhere("+")))
    (answers,) = results.rglob("*.answers.json")
    answers.unlink()
    assert printed(results) == NO_RESULTS


def test_without_results_one_line_says_so(results: Path) -> None:
    assert printed(results) == NO_RESULTS
    results.mkdir()
    assert printed(results) == NO_RESULTS

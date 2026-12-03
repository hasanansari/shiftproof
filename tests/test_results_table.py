"""The Markdown tables of stored results, with the baselines of each set below them."""

import json
from pathlib import Path

import pytest
from typer.testing import Result

from tests.built_sets import BuiltSets, command

ROOT = Path(__file__).parents[1]
GOLDEN = Path(__file__).parent / "golden"
ONLY_SUITE_A = pytest.mark.parametrize("sets_built_once", ["suite a"], indirect=True)
ONLY_SUITE_B = pytest.mark.parametrize("sets_built_once", ["suite b"], indirect=True)
ONLY_SUITE_C = pytest.mark.parametrize("sets_built_once", ["suite c"], indirect=True)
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


@ONLY_SUITE_C
def test_table_of_suite_c(sets: BuiltSets, results: Path) -> None:
    repaired = sets.tried_twice("repaired", first="---", final="++-")
    without_attempts = sets.answers("without-attempts", "++-")
    add(sets, results, with_tokens(repaired, (12_000, 2_400)), without_attempts)
    expected = (GOLDEN / "results_c.md").read_text(encoding="utf-8")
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


# These suites have a method that knows the key.
@pytest.mark.parametrize(
    ("sets_built_once", "from_the_key"),
    [("suite b", "made the key"), ("suite c", "from the key")],
    indirect=["sets_built_once"],
)
def test_every_method_without_a_model_is_marked(
    from_the_key: str, sets: BuiltSets, results: Path
) -> None:
    add(sets, results, sets.answers("name", sets.everywhere("+")))
    model, *methods = names(printed(results))
    assert model == "maker/name, prompt v1"
    baselines = command(*sets.suite.group, "baselines", sets.first).stdout
    _, *rows = baselines.split("\n\n")[1].splitlines()
    marks = {"*": "probe", "+": from_the_key}
    assert methods == [
        f"{name.rstrip('*+')} ({marks.get(name[-1], 'baseline')})"
        for name in (row.split()[0] for row in rows)
    ]


def test_the_name_of_a_row_has_the_settings_before_the_cases(
    sets: BuiltSets, results: Path
) -> None:
    settings = {"settings": {"max_tokens": 50_000, "reasoning_effort": "low"}}
    add(sets, results, sets.answers("name", "++", changes=settings))
    first, *_ = names(printed(results))
    asked = f"2 of {len(sets.right_answers())} cases"
    words = "max tokens 50,000, reasoning effort low"
    assert first == f"maker/name, prompt v1, {words}, {asked}"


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


README = """# Title

<!-- results:start -->
Something typed by hand.
<!-- results:end -->

The rest, with no newline at the end."""


@pytest.fixture
def readme(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "README.md"
    path.write_text(README, encoding="utf-8")
    return path


def write_readme(results: Path) -> Result:
    return command("results", "table", "--results-dir", results, "--write-readme")


@ONLY_SUITE_A
def test_only_the_block_in_the_readme_is_replaced(
    sets: BuiltSets, results: Path, readme: Path
) -> None:
    add(sets, results, sets.answers("name", sets.everywhere("+")))
    result = write_readme(results)
    assert (result.exit_code, result.stderr) == (0, "")
    assert result.stdout == "wrote the tables to README.md\n"
    expected = README.replace("Something typed by hand.\n", printed(results))
    assert readme.read_text(encoding="utf-8") == expected

    assert write_readme(results).exit_code == 0
    assert readme.read_text(encoding="utf-8") == expected


def test_without_the_flag_the_readme_stays(results: Path, readme: Path) -> None:
    assert printed(results) == NO_RESULTS
    assert readme.read_text(encoding="utf-8") == README


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(README.replace("<!-- results:start -->", ""), id="no start"),
        pytest.param(README.replace("<!-- results:end -->", ""), id="no end"),
        pytest.param("<!-- results:end -->\n<!-- results:start -->\n", id="swapped"),
    ],
)
def test_a_readme_without_both_markers_is_refused(
    text: str, results: Path, readme: Path
) -> None:
    readme.write_text(text, encoding="utf-8")
    result = write_readme(results)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        "cannot write README.md: the markers for the table of results are missing\n"
    )
    assert readme.read_text(encoding="utf-8") == text


def test_a_missing_readme_is_refused(results: Path, readme: Path) -> None:
    readme.unlink()
    result = write_readme(results)
    assert result.exit_code == 2
    assert result.stderr == "cannot read README.md: No such file or directory\n"


def test_the_readme_has_the_tables_of_the_stored_results() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, _, rest = readme.partition("<!-- results:start -->\n")
    block, _, _ = rest.partition("<!-- results:end -->")
    assert block == printed(ROOT / "results"), (
        "README.md does not show what is in results/. To write it again: "
        "uv run shiftproof results table --write-readme"
    )

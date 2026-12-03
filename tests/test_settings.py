"""What a run was asked with is told apart in its name, its row and every report."""

import re
from pathlib import Path
from typing import NamedTuple

import pytest

from shiftproof.results.store import file_name
from shiftproof.scoring.answers import Meta, RulesMode
from shiftproof.scoring.attempts import MetaWithAttempts
from shiftproof.scoring.settings import Settings
from tests.built_sets import BuiltSets
from tests.test_compare_commands import compare
from tests.test_dry_run_commands import dry_run, refusal
from tests.test_results_add import add as try_to_add
from tests.test_results_add import one_file_was_added
from tests.test_results_table import add, names, printed

# On GitHub, Typer colours usage errors, which splits an option name.
COLOUR_CODES = re.compile(r"\x1b\[[0-9;]*m")


class Example(NamedTuple):
    value: int | float | str
    words: str
    part_of_a_name: str


EXAMPLES = {
    "max_tokens": Example(20_000, "max tokens 20,000", "max-tokens-20000"),
    "reasoning_effort": Example("low", "reasoning effort low", "reasoning-effort-low"),
    "temperature": Example(0.2, "temperature 0.2", "temperature-0.2"),
    "sampling_seed": Example(7, "sampling seed 7", "sampling-seed-7"),
}
ALL = {name: example.value for name, example in EXAMPLES.items()}
ALL_IN_WORDS = ", ".join(example.words for example in EXAMPLES.values())
# A setting that is added later has no example yet, and then these tests fail.
each_setting = pytest.mark.parametrize("name", Settings.model_fields)


@pytest.fixture
def results(tmp_path: Path) -> Path:
    return tmp_path / "results"


def options_for(*names: str) -> list[object]:
    return [
        each
        for name in names
        for each in (f"--{name.replace('_', '-')}", EXAMPLES[name].value)
    ]


def meta_with(settings: dict[str, int | float | str]) -> Meta:
    return Meta(
        model="maker/name",
        prompt_version="v1",
        rules=RulesMode.GIVEN,
        epochs=1,
        cases=1,
        settings=Settings.model_validate(settings),
    )


@each_setting
def test_a_setting_is_written_down_only_if_it_was_given(name: str) -> None:
    value = EXAMPLES[name].value
    assert Settings().model_dump(mode="json") == {}
    assert Settings.model_validate({name: value}).model_dump() == {name: value}


@each_setting
def test_a_dry_run_takes_every_setting_and_adds_one_line(
    sets: BuiltSets, name: str
) -> None:
    shown = dry_run(sets, *options_for(name))
    line = f"settings: {EXAMPLES[name].words}\n"
    assert f"\n{line}" in shown
    assert shown.replace(line, "") == dry_run(sets)


def test_all_settings_share_a_line(sets: BuiltSets) -> None:
    assert f"\nsettings: {ALL_IN_WORDS}\n" in dry_run(sets, *options_for(*EXAMPLES))


@each_setting
def test_the_name_of_a_result_has_a_setting_only_if_it_was_given(name: str) -> None:
    value, _, part = EXAMPLES[name]
    assert file_name(meta_with({})) == "maker-name__rules-given__v1.answers.json"
    assert file_name(meta_with({name: value})) == (
        f"maker-name__rules-given__{part}__v1.answers.json"
    )


def test_the_parts_of_a_name_keep_their_order() -> None:
    meta = MetaWithAttempts(
        model="mockllm/model",
        prompt_version="v1",
        rules=RulesMode.GIVEN,
        epochs=1,
        cases=3,
        settings=Settings.model_validate(dict(reversed(ALL.items()))),
        max_connections=1,
        attempts=3,
    )
    # Written out in full, because stored results are found under these names.
    assert file_name(meta) == (
        "mockllm-model__rules-given__attempts-3__max-tokens-20000"
        "__reasoning-effort-low__temperature-0.2__sampling-seed-7__v1.answers.json"
    )


@each_setting
def test_a_setting_keeps_two_results_apart(
    sets: BuiltSets, results: Path, name: str
) -> None:
    marks = sets.everywhere("+")
    given = {"model": "maker/name", "settings": {name: EXAMPLES[name].value}}
    usual, other = (
        one_file_was_added(try_to_add(sets, answers, results))
        for answers in (
            sets.answers("name", marks),
            sets.answers("other", marks, changes=given),
        )
    )
    assert usual.parent == other.parent
    assert EXAMPLES[name].part_of_a_name in other.name
    first, second, *_ = names(printed(results))
    assert {first, second} == {
        "maker/name, prompt v1",
        f"maker/name, prompt v1, {EXAMPLES[name].words}",
    }


def test_compare_shows_the_settings_of_both_sides(sets: BuiltSets) -> None:
    marks = sets.everywhere("+")
    a = sets.answers("a", marks, changes={"settings": {"reasoning_effort": "low"}})
    b = sets.answers("b", marks, changes={"settings": ALL})
    _, stdout, _ = compare(sets, a, b)
    of_a, of_b = stdout.split("\n\n")[0].split("\nB\n")
    assert of_a.endswith("\n  settings: reasoning effort low")
    assert of_b.endswith(f"\n  settings: {ALL_IN_WORDS}")


def test_compare_says_which_side_had_no_settings(sets: BuiltSets) -> None:
    marks = sets.everywhere("+")
    usual = sets.answers("usual", marks)
    other = sets.answers("other", marks, changes={"settings": ALL})
    for a, b, in_order in (
        (usual, other, ["none set", ALL_IN_WORDS]),
        (other, usual, [ALL_IN_WORDS, "none set"]),
    ):
        _, stdout, _ = compare(sets, a, b)
        lines = [line for line in stdout.splitlines() if "settings" in line]
        assert lines == [f"  settings: {words}" for words in in_order]
    assert "settings" not in compare(sets, usual, usual).stdout


def test_connections_are_reported_and_are_no_setting(
    sets: BuiltSets, results: Path
) -> None:
    shown = dry_run(sets, "--max-connections", 1)
    line = "requests at once: at most 1\n"
    assert f"\n{line}" in shown
    assert shown.replace(line, "") == dry_run(sets)

    one = {"max_connections": 1}
    add(sets, results, sets.answers("name", sets.everywhere("+"), changes=one))
    (stored,) = results.rglob("*.answers.json")
    assert stored.name == "maker-name__rules-given__v1.answers.json"
    first, *_ = names(printed(results))
    assert first == "maker/name, prompt v1"


@pytest.mark.parametrize(
    "options",
    [
        ("--max-tokens", 0),
        ("--reasoning-effort", "xhigh"),
        ("--temperature", -0.1),
        ("--temperature", 2.1),
        ("--sampling-seed", -1),
        ("--max-connections", 0),
    ],
)
def test_a_value_out_of_range_is_refused(
    sets: BuiltSets, options: tuple[object, ...]
) -> None:
    arguments = ("--model", "maker/name", "--dry-run", *options)
    result = sets.run_command(*arguments)
    assert (result.exit_code, result.stdout) == (2, "")
    assert str(options[0]) in COLOUR_CODES.sub("", result.stderr)


def test_a_temperature_that_is_no_number_is_refused(sets: BuiltSets) -> None:
    options = ("--model", "maker/name", "--dry-run", "--temperature", "nan")
    assert refusal(sets, *options) == "temperature: Input should be a finite number"


def test_a_sampling_seed_is_refused_with_more_than_one_epoch(sets: BuiltSets) -> None:
    options = ("--model", "maker/name", "--dry-run", "--sampling-seed", 7)
    assert refusal(sets, *options, "--epochs", 2) == (
        "--sampling-seed needs --epochs 1, every epoch would get the same seed"
    )


@pytest.mark.parametrize(
    "changes", [{"max_tokens": 9000}, {"settings": {"top_p": 0.5}}], ids=str
)
def test_a_setting_that_nobody_knows_is_refused(
    sets: BuiltSets, changes: dict[str, object]
) -> None:
    answers = sets.answers("name", sets.everywhere("+"), changes=changes)
    result = sets.command("score", sets.first, answers)
    assert (result.exit_code, result.stdout) == (2, "")
    assert "Extra inputs are not permitted" in result.stderr

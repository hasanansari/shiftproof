"""All suites announce a run through the same code, so they share these tests."""

import json
import socket
from pathlib import Path
from typing import Never

import pytest

from tests.built_sets import BuiltSets, command
from tests.test_compare_commands import ONLY_SUITE_A, WITH_REPAIRS, golden

MODEL = ("--model", "maker/name")
PRICES = ("--price-in", 1, "--price-out", 4)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object) -> Never:
        pytest.fail("a dry run opened a connection")

    monkeypatch.setattr(socket, "socket", refuse)


def dry_run(sets: BuiltSets, *options: object) -> str:
    arguments = (*sets.suite.group, "run", sets.first, *MODEL, "--dry-run", *options)
    result = command(*arguments)
    assert (result.exit_code, result.stderr) == (0, "")
    return result.stdout


def refusal(sets: BuiltSets, *options: object) -> str:
    result = command(*sets.suite.group, "run", sets.first, *options)
    assert (result.exit_code, result.stdout) == (2, "")
    (line,) = result.stderr.splitlines()
    return line


def row(output: str, name: str) -> list[float]:
    (line,) = [line for line in output.splitlines() if line.startswith(f"{name}  ")]
    cells = line.removeprefix(name).split()
    return [float(cell.replace(",", "")) for cell in cells]


@pytest.mark.parametrize(
    ("sets_built_once", "name"),
    [
        pytest.param("suite a", "dry_run_a.txt", id="suite a"),
        pytest.param("suite b", "dry_run_b.txt", id="suite b"),
        pytest.param("suite c", "dry_run_c.txt", id="suite c"),
    ],
    indirect=["sets_built_once"],
)
def test_dry_run_prints_the_golden_text(sets: BuiltSets, name: str) -> None:
    assert dry_run(sets, *PRICES) == golden(name)


def test_prices_add_a_column_and_a_line_and_change_nothing_else(
    sets: BuiltSets,
) -> None:
    without = dry_run(sets)
    assert "price" not in without
    assert "cost" not in without

    *lines, last = dry_run(sets, *PRICES).splitlines()
    assert last == "cost at your prices: 1 in and 4 out per million tokens"
    longer = [
        (line, more)
        for line, more in zip(without.splitlines(), lines, strict=True)
        if line != more
    ]
    assert longer[0][1].split()[-1] == "cost"
    assert all(more.startswith(line) for line, more in longer)
    for _, more in longer[1:]:
        _, tokens_in, tokens_out, cost = more.replace(",", "").split()[-4:]
        by_hand = (int(tokens_in) + 4 * int(tokens_out)) / 1_000_000
        assert float(cost) == pytest.approx(by_hand, abs=0.00005)


def test_a_price_of_nothing_is_still_a_price(sets: BuiltSets) -> None:
    lines = dry_run(sets, "--price-in", 0, "--price-out", 0).splitlines()
    (heading,) = [at for at, line in enumerate(lines) if line.endswith(" cost")]
    assert lines[heading + 1].endswith(" 0.0000")


def test_a_limit_leaves_out_the_other_cases(sets: BuiltSets) -> None:
    two, one = (dry_run(sets, "--limit", limit) for limit in (2, 1))
    assert "\nprompt v1, rules given, 1 epoch of 2 cases\n" in two
    assert "\ncalls for first attempts: 2, 2 cases x 1 epoch\n" in two
    assert row(one, "shortest") == row(one, "longest") == row(one, "all calls")
    both = zip(row(two, "shortest"), row(two, "longest"), strict=True)
    assert row(two, "all calls") == [sum(sizes) for sizes in both]
    assert row(two, "all calls") < row(dry_run(sets), "all calls")


def test_rules_by_name_make_a_shorter_prompt(sets: BuiltSets) -> None:
    unspecified = dry_run(sets, "--rules", "unspecified")
    assert "\nprompt v1, rules unspecified, " in unspecified
    assert row(unspecified, "longest") < row(dry_run(sets), "longest")


@ONLY_SUITE_A
def test_every_epoch_asks_about_every_rota_again(sets: BuiltSets) -> None:
    once, twice = dry_run(sets), dry_run(sets, "--epochs", 2)
    assert "\nSuite A has no repairs\n" in twice
    assert "every case uses every attempt" not in twice
    assert "\ncalls for first attempts: 22, 11 cases x 2 epochs\n" in twice
    name = "one attempt for each case"
    assert row(twice, name) == [2 * count for count in row(once, name)]


@WITH_REPAIRS
def test_the_loop_adds_what_the_guesses_say(sets: BuiltSets) -> None:
    three = dry_run(sets, "--epochs", 2, "--attempts", 3)
    calls, tokens_in, tokens_out = row(three, "every case passes at once")
    _, prompts = row(three, "all calls")
    assert (tokens_in, tokens_out) == (prompts, 600 * calls)
    # Attempt 2 sends 600 + 300 tokens again, and attempt 3 sends 2 x (600 + 300).
    assert row(three, "every case uses every attempt") == [
        3 * calls,
        3 * prompts + 2700 * calls,
        1800 * calls,
    ]


@WITH_REPAIRS
def test_the_guesses_can_be_set(sets: BuiltSets) -> None:
    sizes = ("--assume-answer-tokens", 1000, "--assume-feedback-tokens", 7)
    two = dry_run(sets, "--attempts", 2, *sizes)
    calls, prompts, tokens_out = row(two, "every case passes at once")
    assert tokens_out == 1000 * calls
    assert row(two, "every case uses every attempt") == [
        2 * calls,
        2 * prompts + 1007 * calls,
        2000 * calls,
    ]
    assert "\na guess: 1,000 tokens in an answer " in two
    assert "\na guess: 7 tokens in the feedback " in two


def test_a_limit_on_tokens_is_shown_and_keeps_the_guess_below_it(
    sets: BuiltSets,
) -> None:
    name = "one attempt for each case" if not sets.suite.group else "every case passes"
    without, high, low = (
        dry_run(sets, *options)
        for options in ((), ("--max-tokens", 5000), ("--max-tokens", 500))
    )
    assert "token limit" not in without
    line = "token limit for each answer: 5,000\n"
    assert line in high
    assert high.replace(line, "") == without
    assert "\na guess: 500 tokens in an answer " in low
    (outcome,) = [line for line in low.splitlines() if line.startswith(name)]
    calls, _, tokens_out = outcome.replace(",", "").split()[-3:]
    assert int(tokens_out) == 500 * int(calls)


@WITH_REPAIRS
def test_a_single_attempt_makes_both_outcomes_the_same(sets: BuiltSets) -> None:
    one = dry_run(sets, "--epochs", 2, "--attempts", 1)
    assert "\nup to 1 attempt for each case\n" in one
    once = row(one, "every case passes at once")
    assert row(one, "every case uses every attempt") == once


def files_below(directory: Path) -> dict[Path, bytes]:
    files = [path for path in directory.rglob("*") if path.is_file()]
    return {path: path.read_bytes() for path in files}


def test_nothing_is_written(
    sets: BuiltSets, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    in_use, unused = tmp_path / "in-use", tmp_path / "unused"
    in_use.mkdir()
    (in_use / "answers.json").write_text("mine", encoding="utf-8")
    before = files_below(tmp_path)
    outputs = {
        dry_run(sets),
        dry_run(sets, "--out", in_use),
        dry_run(sets, "--out", unused),
    }
    assert len(outputs) == 1
    assert files_below(tmp_path) == before
    assert not unused.exists()


def test_the_key_is_not_read(sets: BuiltSets) -> None:
    with_key = dry_run(sets)
    (sets.first / "key.json").unlink()
    assert dry_run(sets) == with_key


@pytest.mark.parametrize(
    "name", ["", "name", "/name", "maker/", "maker name/x", "maker/a b", "maker\n/x"]
)
@ONLY_SUITE_A
def test_a_malformed_model_name_is_refused(sets: BuiltSets, name: str) -> None:
    line = refusal(sets, "--model", name, "--dry-run")
    assert line.startswith("--model has to look like provider/name, and it is '")


def test_cases_that_were_changed_are_refused(sets: BuiltSets) -> None:
    path = min((sets.first / sets.suite.case_directory).iterdir())
    path.write_text(json.dumps(json.loads(path.read_text())), encoding="utf-8")
    line = refusal(sets, *MODEL, "--dry-run")
    where = sets.first / sets.suite.case_directory
    assert line.startswith(f"the files in {where} have changed since they were written")


@pytest.mark.parametrize("option", ["--price-in", "--price-out"])
@ONLY_SUITE_A
def test_one_price_alone_is_refused(sets: BuiltSets, option: str) -> None:
    line = refusal(sets, *MODEL, "--dry-run", option, 1)
    assert line == "--price-in and --price-out go together"


@pytest.mark.parametrize("option", [PRICES, ("--assume-answer-tokens", 600)])
def test_a_real_run_refuses_what_only_a_dry_run_uses(
    sets: BuiltSets, tmp_path: Path, option: tuple[object, ...]
) -> None:
    out = tmp_path / "out"
    line = refusal(sets, *MODEL, "--out", out, *option)
    assert line == "--price-in, --price-out and the --assume options need --dry-run"
    assert not out.exists()


def test_a_real_run_still_needs_a_directory(sets: BuiltSets) -> None:
    line = refusal(sets, *MODEL)
    assert line == "--out is needed, except with --dry-run"


def test_readme_shows_a_real_dry_run_of_suite_c(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    weeks = tmp_path / "thirty-weeks"
    command("roster", "build", "--seed", 1, "--copies", 10, "--out", weeks)
    options = ("--model", "openai/example", "--dry-run", *PRICES)
    printed = command("roster", "run", weeks, *options).stdout
    _, _, after = readme.partition("The second command prints:\n\n")
    assert after.startswith(f"```text\n{printed}```\n")

"""Stored results are scored again with a key that is built from the manifest."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest
from typer.testing import Result

from tests.built_sets import BuiltSets, command

# What is checked does not depend on the suite, and Suite A is built faster.
ONLY_SUITE_A = pytest.mark.parametrize("sets_built_once", ["suite a"], indirect=True)


class Stored(NamedTuple):
    """A results directory with one set and two results."""

    results: Path
    set_directory: Path
    sets: BuiltSets

    def manifest(self) -> Path:
        return self.set_directory / "manifest.json"

    def edit_manifest(self, **changes: object) -> None:
        document = json.loads(self.manifest().read_text())
        self.manifest().write_text(json.dumps(document | changes))

    def answers(self, name: str) -> Path:
        (path,) = self.set_directory.glob(f"maker-{name}__*")
        return path

    def verify(self) -> Result:
        return command("results", "verify", "--results-dir", self.results)


@pytest.fixture
def stored(sets: BuiltSets, tmp_path: Path) -> Stored:
    results = tmp_path / "results"
    for name, mark in (("good", "+"), ("poor", "-")):
        answers = sets.answers(name, sets.everywhere(mark))
        added = command("results", "add", sets.first, answers, "--results-dir", results)
        assert added.exit_code == 0
    return Stored(results, Path(added.stdout.rstrip("\n")).parent, sets)


def test_good_and_poor_answers_verify_alike(stored: Stored) -> None:
    result = stored.verify()
    assert (result.exit_code, result.stderr) == (0, "")
    assert result.stdout == "2 results in 1 set verified\n"


@ONLY_SUITE_A
def test_the_manifest_is_enough_to_build_the_set(stored: Stored) -> None:
    """Nothing is read from the directory that the set was first written to."""
    for path in sorted(stored.sets.first.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    assert stored.verify().exit_code == 0


def edit_the_fingerprint(stored: Stored) -> list[str]:
    stored.edit_manifest(fingerprint="0" * 64)
    real = stored.sets.fingerprint(stored.sets.first)[:12]
    return [
        f"{stored.manifest()} is for the set 000000000000, and the set built from it "
        f"is {real}. The generator has changed, or the file was edited"
    ]


def edit_the_seed(stored: Stored) -> list[str]:
    stored.edit_manifest(seed=2)
    first, second = (
        stored.sets.fingerprint(directory)[:12]
        for directory in (stored.sets.first, stored.sets.second)
    )
    return [
        f"{stored.manifest()} is for the set {first}, and the set built from it is "
        f"{second}. The generator has changed, or the file was edited",
        *(
            f"{stored.answers(name)} was made on the set {first}, and the set built "
            f"from its manifest is {second}"
            for name in ("good", "poor")
        ),
    ]


def break_the_manifest(stored: Stored) -> list[str]:
    stored.edit_manifest(suite="d", copies=0)
    return [
        f"{stored.manifest()} is not valid: suite: Input should be 'a', 'b' or 'c' "
        "copies: Input should be greater than 0"
    ]


def remove_the_manifest(stored: Stored) -> list[str]:
    stored.manifest().unlink()
    return [f"cannot read {stored.manifest()}: No such file or directory"]


def swap_in_answers_to_another_set(stored: Stored) -> list[str]:
    path, sets = stored.answers("good"), stored.sets
    first, second = map(sets.fingerprint, (sets.first, sets.second))
    path.write_text(path.read_text().replace(first, second))
    return [
        f"{path} was made on the set {second[:12]}, and the set built from its "
        f"manifest is {first[:12]}"
    ]


def cut_off_the_answers(stored: Stored) -> list[str]:
    path = stored.answers("good")
    path.write_text('{"meta": ')
    return [
        f"{path} is not valid: Invalid JSON: EOF while parsing a value at line 1 "
        "column 9"
    ]


def drop_the_name_of_the_set(stored: Stored) -> list[str]:
    path = stored.answers("good")
    document = json.loads(path.read_text())
    del document["meta"]["set"]
    path.write_text(json.dumps(document))
    return [f"{path} does not say which set it was made on"]


def answer_a_case_that_does_not_exist(stored: Stored) -> list[str]:
    path = stored.answers("good")
    document = json.loads(path.read_text())
    cases = document["runs"][0]["cases"]
    cases["case-999"] = cases.pop(min(cases))
    path.write_text(json.dumps(document))
    return [f"{path} has 1 answer to cases that are not in its set"]


@ONLY_SUITE_A
@pytest.mark.parametrize(
    "damage",
    [
        edit_the_fingerprint,
        edit_the_seed,
        break_the_manifest,
        remove_the_manifest,
        swap_in_answers_to_another_set,
        cut_off_the_answers,
        drop_the_name_of_the_set,
        answer_a_case_that_does_not_exist,
    ],
)
def test_each_problem_has_a_line(
    damage: Callable[[Stored], list[str]], stored: Stored
) -> None:
    lines = damage(stored)
    result = stored.verify()
    assert (result.exit_code, result.stderr) == (1, "")
    assert result.stdout.splitlines() == lines


@ONLY_SUITE_A
def test_one_problem_does_not_hide_the_next(stored: Stored) -> None:
    empty_set = stored.results / "a" / "seed-0-copies-1"
    empty_set.mkdir(parents=True)
    cut_off_the_answers(stored)
    stored.answers("poor").write_text("[]")
    result = stored.verify()
    assert result.exit_code == 1
    named = [line.split(" is not valid")[0] for line in result.stdout.splitlines()]
    assert named == [
        f"cannot read {empty_set / 'manifest.json'}: No such file or directory",
        str(stored.answers("good")),
        str(stored.answers("poor")),
    ]


def verify(results: Path) -> tuple[int, str, str]:
    result = command("results", "verify", "--results-dir", results)
    return result.exit_code, result.stdout, result.stderr


def test_nothing_to_verify_is_no_problem(tmp_path: Path) -> None:
    empty, with_a_readme = tmp_path / "empty", tmp_path / "with-a-readme"
    empty.mkdir()
    with_a_readme.mkdir()
    (with_a_readme / "README.md").touch()
    for results in (tmp_path / "missing", empty, with_a_readme):
        assert verify(results) == (0, "no results to verify\n", "")


def test_a_results_directory_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    in_the_way = tmp_path / "results"
    in_the_way.touch()
    refusal = f"cannot read {in_the_way}: Not a directory\n"
    assert verify(in_the_way) == (2, "", refusal)


@pytest.mark.parametrize("name", ["verify", "table"])
def test_a_set_of_suite_c_is_refused_for_now(name: str, stored: Stored) -> None:
    """The results of the other suites are not reported either, so none looks fine."""
    stored.edit_manifest(suite="c")
    result = command("results", name, "--results-dir", stored.results)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == "Suite C results are not supported yet\n"

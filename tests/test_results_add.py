"""Answers of real runs are kept next to the manifest of the set they were made on."""

import json
from pathlib import Path

import pytest
from typer.testing import Result

from tests.built_sets import BuiltSets, command

ONLY_SUITE_A = pytest.mark.parametrize("sets_built_once", ["suite a"], indirect=True)
ONLY_SUITE_B = pytest.mark.parametrize("sets_built_once", ["suite b"], indirect=True)
ONLY_SUITE_C = pytest.mark.parametrize("sets_built_once", ["suite c"], indirect=True)


def add(sets: BuiltSets, answers: Path, results: Path) -> Result:
    return command("results", "add", sets.first, answers, "--results-dir", results)


def files_in(directory: Path) -> list[str]:
    files = (path for path in directory.rglob("*") if path.is_file())
    return sorted(path.relative_to(directory).as_posix() for path in files)


def one_file_was_added(result: Result) -> Path:
    assert (result.exit_code, result.stderr) == (0, "")
    return Path(result.stdout.rstrip("\n"))


def refusal(result: Result) -> str:
    assert (result.exit_code, result.stdout) == (2, "")
    return result.stderr


@ONLY_SUITE_A
def test_a_result_of_suite_a(sets: BuiltSets, tmp_path: Path) -> None:
    results, answers = tmp_path / "results", sets.answers("name", "+" * 11)
    place = one_file_was_added(add(sets, answers, results))
    assert files_in(results) == [
        "a/seed-1-copies-1/maker-name__rules-given__v1.answers.json",
        "a/seed-1-copies-1/manifest.json",
    ]
    assert place == results / files_in(results)[0]


@ONLY_SUITE_B
def test_a_result_of_suite_b_has_the_attempts_in_its_name(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results = tmp_path / "results"
    changes = {"attempts": 3, "rules": "unspecified"}
    add(sets, sets.answers("name", "++++", changes=changes), results)
    assert files_in(results) == [
        "b/seed-1-copies-1/maker-name__rules-unspecified__attempts-3__v1.answers.json",
        "b/seed-1-copies-1/manifest.json",
    ]


@ONLY_SUITE_C
def test_a_result_of_suite_c_has_the_attempts_in_its_name(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results = tmp_path / "results"
    answers = sets.tried_twice("name", first="-+-", final="++-")
    place = one_file_was_added(add(sets, answers, results))
    assert files_in(results) == [
        "c/seed-1-copies-1/maker-name__rules-given__attempts-2__v1.answers.json",
        "c/seed-1-copies-1/manifest.json",
    ]
    assert place == results / files_in(results)[0]


def test_a_limit_on_tokens_keeps_two_results_apart(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results, marks = tmp_path / "results", sets.everywhere("+")
    limited = sets.answers("limited", marks, changes={"max_tokens": 50_000})
    one_file_was_added(add(sets, limited, results))
    other = {"model": "maker/limited", "max_tokens": 9000}
    place = one_file_was_added(
        add(sets, sets.answers("other", marks, changes=other), results)
    )
    assert place.name == "maker-limited__rules-given__max-tokens-9000__v1.answers.json"
    assert len(files_in(results)) == 3


def test_both_files_are_copied_byte_for_byte(sets: BuiltSets, tmp_path: Path) -> None:
    answers = sets.answers("name", sets.everywhere("+"))
    # Another layout than our own, which must survive.
    compact = json.dumps(json.loads(answers.read_text()), separators=(",", ":"))
    answers.write_bytes(compact.encode() + b"\r\n")
    place = one_file_was_added(add(sets, answers, tmp_path / "results"))
    assert place.read_bytes() == answers.read_bytes()
    original = sets.first / "manifest.json"
    assert place.with_name("manifest.json").read_bytes() == original.read_bytes()


@ONLY_SUITE_A
@pytest.mark.parametrize(
    ("model", "start"),
    [
        ("openai/gpt-5", "openai-gpt-5__"),
        ("ollama/qwen2.5:14b", "ollama-qwen2.5-14b__"),
        ("a_b/Ümlaut c", "a_b--mlaut-c__"),
        ("../../elsewhere", "..-..-elsewhere__"),
    ],
)
def test_other_characters_in_a_model_name_become_hyphens(
    model: str, start: str, sets: BuiltSets, tmp_path: Path
) -> None:
    answers = sets.answers("name", "+" * 11, changes={"model": model})
    place = one_file_was_added(add(sets, answers, tmp_path / "results"))
    assert place.name == f"{start}rules-given__v1.answers.json"
    assert place.parent == tmp_path / "results" / "a" / "seed-1-copies-1"


def test_a_second_result_of_the_same_name_is_refused(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results = tmp_path / "results"
    first = sets.answers("first", sets.everywhere("+"), changes={"model": "a/b"})
    second = sets.answers("second", sets.everywhere("-"), changes={"model": "a-b"})
    place = one_file_was_added(add(sets, first, results))
    message = refusal(add(sets, second, results))
    assert message == f"{place} is there already. Remove it first to replace it\n"
    assert place.read_bytes() == first.read_bytes()

    place.unlink()
    assert one_file_was_added(add(sets, second, results)) == place


def test_results_of_one_set_share_its_directory(
    sets: BuiltSets, tmp_path: Path
) -> None:
    for name in ("one", "two"):
        answers = sets.answers(name, sets.everywhere("+"))
        one_file_was_added(add(sets, answers, tmp_path / "results"))
    assert len(files_in(tmp_path / "results")) == 3


def test_answers_to_another_set_are_refused(sets: BuiltSets, tmp_path: Path) -> None:
    results = tmp_path / "results"
    second = sets.fingerprint(sets.second)
    answers = sets.answers("name", sets.everywhere("+"), changes={"set": second})
    first = sets.fingerprint(sets.first)
    assert refusal(add(sets, answers, results)) == (
        "the answers were made on another set: their fingerprint is "
        f"{second[:12]}, and the set of the key has {first[:12]}\n"
    )
    assert not results.exists()


def test_answers_that_do_not_name_their_set_are_refused(
    sets: BuiltSets, tmp_path: Path
) -> None:
    answers = sets.answers("name", sets.everywhere("+"), changes={"set": None})
    message = refusal(add(sets, answers, tmp_path / "results"))
    assert message.startswith(f"{answers} does not say which set it was made on. ")


def test_a_stored_manifest_of_another_generator_is_a_conflict(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results = tmp_path / "results"
    place = one_file_was_added(
        add(sets, sets.answers("old", sets.everywhere("+")), results)
    )
    manifest = place.with_name("manifest.json")
    stale = json.loads(manifest.read_text()) | {"fingerprint": "0" * 64}
    manifest.write_text(json.dumps(stale))

    new = sets.answers("new", sets.everywhere("+"))
    assert refusal(add(sets, new, results)) == (
        f"{manifest} has the fingerprint 000000000000, and this set has "
        f"{sets.fingerprint(sets.first)[:12]}. The generator has changed between the "
        "two, so the older results are stale\n"
    )
    assert json.loads(manifest.read_text()) == stale
    assert len(files_in(results)) == 2


def test_a_set_without_a_manifest_is_refused(sets: BuiltSets, tmp_path: Path) -> None:
    answers = sets.answers("name", sets.everywhere("+"))
    (sets.first / "manifest.json").unlink()
    message = refusal(add(sets, answers, tmp_path / "results"))
    assert message.startswith(f"cannot read {sets.first / 'manifest.json'}: ")


def test_a_results_directory_that_is_a_file_is_refused(
    sets: BuiltSets, tmp_path: Path
) -> None:
    results = tmp_path / "results"
    results.touch()
    answers = sets.answers("name", sets.everywhere("+"))
    assert refusal(add(sets, answers, results)).startswith(f"cannot write {results}")

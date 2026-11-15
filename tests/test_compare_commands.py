"""Both suites compare two files through the same code, so they share these tests."""

import json
from pathlib import Path
from typing import NamedTuple

import pytest

from tests.built_sets import BuiltSets

GOLDEN = Path(__file__).parent / "golden"
ONLY_SUITE_A = pytest.mark.parametrize("sets_built_once", ["suite a"], indirect=True)
ONLY_SUITE_B = pytest.mark.parametrize("sets_built_once", ["suite b"], indirect=True)


class Printed(NamedTuple):
    exit_code: int
    stdout: str
    stderr: str


def compare(sets: BuiltSets, a: Path, b: Path, *options: str) -> Printed:
    result = sets.command("compare", sets.first, a, b, *options)
    return Printed(result.exit_code, result.stdout, result.stderr)


def refusal(sets: BuiltSets, a: Path, b: Path) -> str:
    """The one line that a refused comparison prints, without any number."""
    exit_code, stdout, stderr = compare(sets, a, b, "--fail-if-worse")
    assert (exit_code, stdout, stderr.count("\n")) == (2, "", 1)
    return stderr.rstrip("\n")


def golden(name: str) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8")


@ONLY_SUITE_A
def test_compare_prints_the_golden_text(sets: BuiltSets) -> None:
    a = sets.answers("one", "++++-++---", "++--+-+---", "+++-+++---")
    b = sets.answers("two", "+++-+-+-+-+", "+-+-+---+++")
    assert compare(sets, a, b).stdout == golden("compare.txt")


@ONLY_SUITE_B
def test_cover_compare_prints_the_golden_text(sets: BuiltSets) -> None:
    a = sets.answers("one", "++-+", "+--+", changes={"attempts": 3})
    b = sets.answers("two", "+---", "----", changes={"attempts": 1})
    assert compare(sets, a, b).stdout == golden("cover_compare.txt")


def test_a_file_does_not_differ_from_itself(sets: BuiltSets) -> None:
    marks = "+-" + sets.everywhere("+")[2:]
    same = sets.answers("same", marks)
    exit_code, stdout, stderr = compare(sets, same, same, "--fail-if-worse")
    assert (exit_code, stderr) == (0, "")
    assert "B minus A: 0.0 points (0.0 to 0.0)\n" in stdout
    assert stdout.endswith("\n\nno clear difference\n")


def test_everything_right_is_better_than_everything_wrong(sets: BuiltSets) -> None:
    right = sets.answers("right", sets.everywhere("+"))
    wrong = sets.answers("wrong", sets.everywhere("-"))
    cases = len(sets.right_answers())
    exit_code, stdout, _ = compare(sets, wrong, right, "--fail-if-worse")
    assert exit_code == 0
    assert "B minus A: +100.0 points (+100.0 to +100.0)\n" in stdout
    assert f"by A only 0, by B only {cases}, by both 0, by neither 0\n" in stdout
    assert stdout.endswith("\n\nB is better\n")


def test_only_the_gate_turns_a_drop_into_a_failure(sets: BuiltSets) -> None:
    right = sets.answers("right", sets.everywhere("+"))
    wrong = sets.answers("wrong", sets.everywhere("-"))
    shown, gated = (
        compare(sets, right, wrong),
        compare(sets, right, wrong, "--fail-if-worse"),
    )
    assert shown.stdout.endswith("\n\nA is better\n")
    assert gated.stdout == shown.stdout
    assert (shown.exit_code, gated.exit_code) == (0, 1)


def test_a_drop_that_is_not_clear_passes_the_gate(sets: BuiltSets) -> None:
    right = sets.answers("right", sets.everywhere("+"))
    one_wrong = sets.answers("one-wrong", "-" + sets.everywhere("+")[1:])
    exit_code, stdout, _ = compare(sets, right, one_wrong, "--fail-if-worse")
    assert exit_code == 0
    assert stdout.endswith(
        "\n\nno clear difference\nthe set is too small to tell, use more copies\n"
    )


def test_a_case_that_one_file_lacks_failed_there(sets: BuiltSets) -> None:
    right = sets.answers("right", sets.everywhere("+"))
    lacking = sets.answers("lacking", "." + sets.everywhere("+")[1:])
    both = len(sets.right_answers()) - 1
    _, stdout, _ = compare(sets, right, lacking)
    assert f"by A only 1, by B only 0, by both {both}, by neither 0\n" in stdout


def test_only_cases_that_both_were_asked_are_compared(sets: BuiltSets) -> None:
    cases = len(sets.right_answers())
    limited = sets.answers("limited", "+++")
    whole = sets.answers("whole", "+++" + sets.everywhere("-")[3:])
    for a, b in ((limited, whole), (whole, limited)):
        _, stdout, _ = compare(sets, a, b)
        assert stdout.count("not asked and not scored") == 1
        assert f"1 epoch of 3 cases\n  not asked and not scored: {cases - 3} " in stdout
        assert "\n3 cases compared on " in stdout
        assert "by A only 0, by B only 0, by both 3, by neither 0\n" in stdout


def test_answers_to_different_sets_are_not_compared(sets: BuiltSets) -> None:
    first, second = map(sets.fingerprint, (sets.first, sets.second))
    a = sets.answers("a", sets.everywhere("+"))
    b = sets.answers("b", sets.everywhere("+"), changes={"set": second})
    assert refusal(sets, a, b) == (
        f"{a} and {b} were made on different sets, {first[:12]} and {second[:12]}"
    )


def test_answers_are_not_compared_with_the_key_of_another_set(sets: BuiltSets) -> None:
    answers = sets.answers("a", sets.everywhere("+"))
    other_key = sets._replace(first=sets.second, second=sets.first)
    assert refusal(other_key, answers, answers).startswith(
        "the answers were made on another set: their fingerprint is "
    )


def test_a_file_that_does_not_name_its_set_is_not_compared(sets: BuiltSets) -> None:
    named = sets.answers("named", sets.everywhere("+"))
    unnamed = sets.answers("unnamed", sets.everywhere("+"), changes={"set": None})
    without_meta = sets.first / "without-meta.json"
    without_meta.write_text(json.dumps({"runs": [{"cases": {}}]}))
    line = (
        " does not say which set it was made on. Use a file from this version, "
        "or run export again if the log is from this version"
    )
    assert refusal(sets, unnamed, named) == f"{unnamed}{line}"
    assert refusal(sets, named, unnamed) == f"{unnamed}{line}"
    assert refusal(sets, named, without_meta) == f"{without_meta}{line}"


def test_a_key_without_a_manifest_is_not_used(sets: BuiltSets) -> None:
    answers = sets.answers("a", sets.everywhere("+"))
    (sets.first / "manifest.json").unlink()
    assert refusal(sets, answers, answers) == (
        f"there is no manifest.json next to {sets.first / 'key.json'} "
        "to say which set it is for"
    )


def test_a_file_that_cannot_be_read_is_named(sets: BuiltSets) -> None:
    answers = sets.answers("a", sets.everywhere("+"))
    missing = sets.first / "missing.json"
    assert refusal(sets, answers, missing).startswith(f"cannot read {missing}: ")


@ONLY_SUITE_A
def test_a_right_verdict_with_the_wrong_date_does_not_pass(sets: BuiltSets) -> None:
    right = sets.answers("right", sets.everywhere("+"))
    document = json.loads(right.read_text(encoding="utf-8"))
    entries = document["runs"][0]["cases"].values()
    claims = [claim for entry in entries for claim in entry["claims"]]
    for claim in claims:
        claim["business_date"] = "2020-01-01"
    wrong_dates = sets.first / "wrong-dates.json"
    wrong_dates.write_text(json.dumps(document), encoding="utf-8")
    clean = len(entries) - len(claims)
    _, stdout, _ = compare(sets, right, wrong_dates)
    assert f"by A only {len(claims)}, by B only 0, by both {clean}, " in stdout


def as_text(entry: object) -> str:
    return entry if isinstance(entry, str) else json.dumps(entry)


def tried_twice(sets: BuiltSets, name: str, first: str, final: str) -> Path:
    path = sets.answers(name, final, changes={"attempts": 2})
    document = json.loads(path.read_text(encoding="utf-8"))
    (run,) = document["runs"]
    run["attempts"] = {
        case_id: [as_text(entry), as_text(run["cases"][case_id])]
        for case_id, entry in sets.run(first).items()
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


@ONLY_SUITE_B
def test_the_first_attempts_are_compared_only_on_request(sets: BuiltSets) -> None:
    right_at_once = tried_twice(sets, "right-at-once", first="++++", final="++++")
    repaired = tried_twice(sets, "repaired", first="----", final="++++")
    final = compare(sets, right_at_once, repaired, "--fail-if-worse")
    assert final.exit_code == 0
    assert "\n4 cases compared on the final attempt, " in final.stdout
    assert "B minus A: 0.0 points (0.0 to 0.0)\n" in final.stdout

    options = ("--first-attempt", "--fail-if-worse")
    first = compare(sets, right_at_once, repaired, *options)
    assert first.exit_code == 1
    assert "\n4 cases compared on the first attempt, " in first.stdout
    assert "B minus A: -100.0 points (-100.0 to -100.0)\n" in first.stdout


@ONLY_SUITE_B
def test_first_attempts_have_to_be_in_both_files(sets: BuiltSets) -> None:
    recorded = tried_twice(sets, "recorded", first="----", final="++++")
    only_final = sets.answers("only-final", "++++")
    result = compare(sets, recorded, only_final, "--first-attempt")
    line = f"{only_final} does not say what the first attempts were\n"
    assert result == (2, "", line)

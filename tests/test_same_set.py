"""Answers can only be scored with the key of the set that they were made on."""

import json
from pathlib import Path

import pytest

from tests.built_sets import SUITES, BuiltSets

pytestmark = pytest.mark.parametrize("sets_built_once", list(SUITES), indirect=True)

UNKNOWN = "set not verified: "
NOT_SAID = f"{UNKNOWN}the answers do not say which set they were made on\n"
NO_MANIFEST = f"{UNKNOWN}there is no manifest.json next to the key\n"


def answers_to_everything(sets: BuiltSets, **changes: str | None) -> Path:
    return sets.answers("answers", sets.everywhere("+"), changes=changes)


def test_answers_to_this_set_are_scored_without_a_note(sets: BuiltSets) -> None:
    answers = answers_to_everything(sets)
    result = sets.command("score", sets.first, answers)
    assert (result.exit_code, result.stderr) == (0, "")
    assert result.stdout.startswith("model: maker/answers\n")


def test_answers_to_another_set_are_not_scored(sets: BuiltSets) -> None:
    answers = answers_to_everything(sets)
    result = sets.command("score", sets.second, answers)
    first, second = map(sets.fingerprint, (sets.first, sets.second))
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        "the answers were made on another set: their fingerprint is "
        f"{first[:12]}, and the set of the key has {second[:12]}\n"
    )


@pytest.mark.parametrize(
    ("says_its_set", "has_a_manifest", "note"),
    [
        pytest.param(False, True, NOT_SAID, id="answers without a set"),
        pytest.param(True, False, NO_MANIFEST, id="key without a manifest"),
        pytest.param(False, False, NOT_SAID, id="neither"),
    ],
)
def test_what_cannot_be_checked_is_scored_with_a_note(
    says_its_set: bool, has_a_manifest: bool, note: str, sets: BuiltSets
) -> None:
    answers = answers_to_everything(sets)
    checked = sets.command("score", sets.first, answers).stdout

    if not says_its_set:
        answers = answers_to_everything(sets, set=None)
    if not has_a_manifest:
        (sets.first / "manifest.json").unlink()
    result = sets.command("score", sets.first, answers)
    assert (result.exit_code, result.stderr) == (0, note)
    assert result.stdout == checked

    as_json = sets.command("score", sets.first, answers, "--format", "json")
    assert as_json.stderr == note
    assert json.loads(as_json.stdout)["meta"]["model"] == "maker/answers"


def test_a_manifest_that_was_edited_does_not_make_another_set_look_right(
    sets: BuiltSets,
) -> None:
    """It can claim any seed, and only the fingerprint is compared."""
    manifest = sets.second / "manifest.json"
    edited = json.loads(manifest.read_text()) | {"seed": 1}
    manifest.write_text(json.dumps(edited))
    answers = answers_to_everything(sets)
    assert sets.command("score", sets.second, answers).exit_code == 2


def test_a_broken_manifest_is_refused(sets: BuiltSets) -> None:
    manifest = sets.first / "manifest.json"
    manifest.write_text("{}")
    answers = answers_to_everything(sets)
    result = sets.command("score", sets.first, answers)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{manifest} is not valid\nsuite: Field required")


def test_a_set_that_is_not_a_fingerprint_is_refused(sets: BuiltSets) -> None:
    answers = answers_to_everything(sets, set="seed 1")
    result = sets.command("score", sets.first, answers)
    assert result.exit_code == 2
    assert "meta.set: String should match pattern" in result.stderr

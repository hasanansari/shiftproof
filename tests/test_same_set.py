"""Answers can only be scored with the key of the set that they were made on."""

import json
from collections.abc import Sequence
from pathlib import Path
from shutil import copytree
from typing import NamedTuple

import pytest
from typer.testing import CliRunner, Result

from shiftproof.case_set import set_fingerprint
from shiftproof.cli import app

UNKNOWN = "set not verified: "
NOT_SAID = f"{UNKNOWN}the answers do not say which set they were made on\n"
NO_MANIFEST = f"{UNKNOWN}there is no manifest.json next to the key\n"


class Suite(NamedTuple):
    build: Sequence[str]
    score: Sequence[str]
    case_directory: str
    nothing_wrong: object


SUITES = {
    "suite a": Suite(["cases"], ["score"], "rotas", {"claims": []}),
    "suite b": Suite(["cover", "build"], ["cover", "score"], "cases", {"cover": None}),
}


def command(*arguments: object) -> Result:
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


class Built(NamedTuple):
    """Two sets with the same case ids."""

    suite: Suite
    first: Path
    second: Path

    def fingerprint(self, directory: Path) -> str:
        return set_fingerprint(directory / self.suite.case_directory)

    def answers(self, made_on: str | None, name: str = "answers.json") -> Path:
        ids = [path.stem for path in (self.first / self.suite.case_directory).iterdir()]
        meta = {
            "model": "maker/name",
            "prompt_version": "v1",
            "rules": "given",
            "epochs": 1,
            "cases": len(ids),
        }
        entries = dict.fromkeys(ids, self.suite.nothing_wrong)
        document = {
            "meta": meta | ({"set": made_on} if made_on else {}),
            "runs": [{"cases": entries}],
        }
        path = self.first.parent / name
        path.write_text(json.dumps(document))
        return path

    def score(self, directory: Path, answers: Path, *options: str) -> Result:
        return command(*self.suite.score, directory / "key.json", answers, *options)


@pytest.fixture(scope="module", params=list(SUITES))
def built_once(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Built:
    directory = tmp_path_factory.mktemp("sets")
    built = Built(SUITES[request.param], directory / "seed-1", directory / "seed-2")
    for seed, out in enumerate((built.first, built.second), start=1):
        options = ("--seed", seed, "--copies", 1, "--out", out)
        assert command(*built.suite.build, *options).exit_code == 0
    return built


@pytest.fixture
def built(built_once: Built, tmp_path: Path) -> Built:
    """Copies, because some of the tests change a set."""
    copies = [
        Path(copytree(directory, tmp_path / directory.name))
        for directory in (built_once.first, built_once.second)
    ]
    return Built(built_once.suite, *copies)


def test_answers_to_this_set_are_scored_without_a_note(built: Built) -> None:
    answers = built.answers(made_on=built.fingerprint(built.first))
    result = built.score(built.first, answers)
    assert (result.exit_code, result.stderr) == (0, "")
    assert result.stdout.startswith("model: maker/name\n")


def test_answers_to_another_set_are_not_scored(built: Built) -> None:
    answers = built.answers(made_on=built.fingerprint(built.first))
    result = built.score(built.second, answers)
    first, second = map(built.fingerprint, (built.first, built.second))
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
    says_its_set: bool, has_a_manifest: bool, note: str, built: Built
) -> None:
    fingerprint = built.fingerprint(built.first)
    checked = built.score(built.first, built.answers(fingerprint)).stdout

    answers = built.answers(fingerprint if says_its_set else None)
    if not has_a_manifest:
        (built.first / "manifest.json").unlink()
    result = built.score(built.first, answers)
    assert (result.exit_code, result.stderr) == (0, note)
    assert result.stdout == checked

    as_json = built.score(built.first, answers, "--format", "json")
    assert as_json.stderr == note
    assert json.loads(as_json.stdout)["meta"]["model"] == "maker/name"


def test_a_manifest_that_was_edited_does_not_make_another_set_look_right(
    built: Built,
) -> None:
    """It can claim any seed, and only the fingerprint is compared."""
    manifest = built.second / "manifest.json"
    edited = json.loads(manifest.read_text()) | {"seed": 1}
    manifest.write_text(json.dumps(edited))
    answers = built.answers(made_on=built.fingerprint(built.first))
    assert built.score(built.second, answers).exit_code == 2


def test_a_broken_manifest_is_refused(built: Built) -> None:
    manifest = built.first / "manifest.json"
    manifest.write_text("{}")
    answers = built.answers(made_on=built.fingerprint(built.first))
    result = built.score(built.first, answers)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{manifest} is not valid\nsuite: Field required")


def test_a_set_that_is_not_a_fingerprint_is_refused(built: Built) -> None:
    answers = built.answers(made_on="seed 1")
    result = built.score(built.first, answers)
    assert result.exit_code == 2
    assert "meta.set: String should match pattern" in result.stderr

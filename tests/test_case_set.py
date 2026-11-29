import json
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path

import pytest
from typer.testing import CliRunner

from shiftproof import __version__
from shiftproof.case_set import Manifest, set_fingerprint
from shiftproof.cli import app

CONTENT = {"case-001.json": b'{"id": 1}\n', "case-002.json": b'{"id": 2}\n'}


@pytest.fixture
def case_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "rotas"
    directory.mkdir()
    for name, content in CONTENT.items():
        (directory / name).write_bytes(content)
    return directory


def test_fingerprint_is_over_the_name_the_size_and_the_bytes_of_each_file(
    case_directory: Path,
) -> None:
    layout = (
        b'case-001.json\x0010\x00{"id": 1}\n'  # the size is 10
        b'case-002.json\x0010\x00{"id": 2}\n'
    )
    assert set_fingerprint(case_directory) == sha256(layout).hexdigest()


def change_one_byte(directory: Path) -> None:
    (directory / "case-002.json").write_bytes(b'{"id": 3}\n')


def add_a_file(directory: Path) -> None:
    (directory / "case-003.json").write_bytes(b"")


def remove_a_file(directory: Path) -> None:
    (directory / "case-002.json").unlink()


def swap_two_names(directory: Path) -> None:
    first, second = CONTENT.values()
    (directory / "case-001.json").write_bytes(second)
    (directory / "case-002.json").write_bytes(first)


def move_a_byte_into_the_next_file(directory: Path) -> None:
    first, second = CONTENT.values()
    (directory / "case-001.json").write_bytes(first[:-1])
    (directory / "case-002.json").write_bytes(first[-1:] + second)


def put_one_file_into_the_other(directory: Path) -> None:
    """Without the sizes, this file would add the same bytes as the two before."""
    first, second = CONTENT.values()
    remove_a_file(directory)
    joined = first + b"case-002.json\x00" + second
    (directory / "case-001.json").write_bytes(joined)


@pytest.mark.parametrize(
    "change",
    [
        change_one_byte,
        add_a_file,
        remove_a_file,
        swap_two_names,
        move_a_byte_into_the_next_file,
        put_one_file_into_the_other,
    ],
)
def test_fingerprint_changes_with_the_case_files(
    change: Callable[[Path], None], case_directory: Path
) -> None:
    before = set_fingerprint(case_directory)
    change(case_directory)
    assert set_fingerprint(case_directory) != before


def test_fingerprint_does_not_change_with_anything_else(case_directory: Path) -> None:
    before = set_fingerprint(case_directory)
    for name in ("key.json", "manifest.json"):
        (case_directory.parent / name).write_text("{}")
    # The commands read *.json, and macOS leaves files like this one behind.
    (case_directory / ".DS_Store").touch()
    renamed = case_directory.rename(case_directory.with_name("cases"))
    assert set_fingerprint(renamed) == before


# A change to the generator or to the way a case is written moves these. Answers that
# were stored before can then no longer be scored with a set that is built again.
FINGERPRINTS = {
    "a": "4bfcc71e20248f8bc8cabbfd066c9fb22f75062b3641b97f3166dc09484d05a0",
    "b": "40a8a4be9650ac0c704fe82b40892cc77eb3071b1ea5864f973489a431a3ad1f",
}


@pytest.mark.parametrize(
    ("command", "suite", "case_directory_name", "cases"),
    [
        pytest.param(["cases"], "a", "rotas", 11, id="suite a"),
        pytest.param(["cover", "build"], "b", "cases", 4, id="suite b"),
    ],
)
def test_both_builders_write_a_manifest(
    command: list[str], suite: str, case_directory_name: str, cases: int, tmp_path: Path
) -> None:
    options = ("--seed", "1", "--copies", "1", "--out", str(tmp_path))
    assert CliRunner().invoke(app, [*command, *options]).exit_code == 0

    text = (tmp_path / "manifest.json").read_text(encoding="utf-8")
    assert json.loads(text) == {
        "suite": suite,
        "seed": 1,
        "copies": 1,
        "cases": cases,
        "generator": __version__,
        "fingerprint": FINGERPRINTS[suite],
    }
    recorded = Manifest.model_validate_json(text).fingerprint
    assert set_fingerprint(tmp_path / case_directory_name) == recorded

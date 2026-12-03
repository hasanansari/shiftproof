"""Where the answers of real runs are kept, and under which names."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from pydantic import ValidationError

from shiftproof.case_set import MANIFEST, Manifest, shortened
from shiftproof.scoring.answers import Meta
from shiftproof.wording import describe_invalid, on_one_line

ParsedT = TypeVar("ParsedT")

ANSWERS = ".answers.json"


class ResultError(Exception):
    """A result cannot be kept or used. The message is one line."""


def read_stored(path: Path, parse: Callable[[bytes], ParsedT]) -> ParsedT:
    try:
        return parse(path.read_bytes())
    except OSError as error:
        raise ResultError(f"cannot read {path}: {error.strerror}") from error
    except ValidationError as error:
        reason = on_one_line(describe_invalid(error))
        raise ResultError(f"{path} is not valid: {reason}") from error


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "-", text)


def file_name(meta: Meta) -> str:
    most = meta.most_attempts()
    attempts = [] if most is None else [f"attempts-{most}"]
    settings = [
        f"{name.replace('_', '-')}-{value}"
        for name, value in meta.settings.given().items()
    ]
    rules = f"rules-{meta.rules}"
    parts = (meta.model, rules, *attempts, *settings, meta.prompt_version)
    return "__".join(map(slug, parts)) + ANSWERS


def directory_of(results: Path, manifest: Manifest) -> Path:
    name = f"seed-{manifest.seed}-copies-{manifest.copies}"
    return results / manifest.suite / name


def _require_the_same_set(stored_file: Path, manifest: Manifest) -> None:
    stored = read_stored(stored_file, Manifest.model_validate_json)
    if stored.fingerprint != manifest.fingerprint:
        raise ResultError(
            f"{stored_file} has the fingerprint {shortened(stored.fingerprint)}, "
            f"and this set has {shortened(manifest.fingerprint)}. The generator has "
            "changed between the two, so the older results are stale"
        )


def place_for(results: Path, manifest: Manifest, meta: Meta) -> Path:
    """Where the answers go, if nothing is in the way."""
    directory = directory_of(results, manifest)
    if (directory / MANIFEST).exists():
        _require_the_same_set(directory / MANIFEST, manifest)
    place = directory / file_name(meta)
    if place.exists():
        raise ResultError(f"{place} is there already. Remove it first to replace it")
    return place


def add(manifest_file: Path, answers_file: Path, place: Path) -> None:
    place.parent.mkdir(parents=True, exist_ok=True)
    stored = place.with_name(MANIFEST)
    if not stored.exists():
        stored.write_bytes(manifest_file.read_bytes())
    place.write_bytes(answers_file.read_bytes())


def _directories_in(directory: Path) -> list[Path]:
    return sorted(path for path in directory.iterdir() if path.is_dir())


def sets_in(results: Path) -> list[Path]:
    """Every directory of a set, with or without a manifest."""
    if not results.exists():
        return []
    suites = _directories_in(results)
    return [each for suite in suites for each in _directories_in(suite)]


def answers_in(set_directory: Path) -> list[Path]:
    return sorted(set_directory.glob(f"*{ANSWERS}"))

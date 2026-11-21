"""Holds stored results against sets that are built again from their manifests."""

from collections.abc import Callable, Iterable, Sequence
from functools import partial
from pathlib import Path
from typing import NamedTuple, TypeVar

from shiftproof.case_set import MANIFEST, Manifest, shortened
from shiftproof.results.store import ResultError, answers_in, read_stored, sets_in
from shiftproof.results.suites import RebuiltSet, build_again, fingerprint_of
from shiftproof.scoring.answers import Meta
from shiftproof.wording import counted

CheckedT = TypeVar("CheckedT")


class StoredResult(NamedTuple):
    path: Path
    meta: Meta
    cells: tuple[str, ...]


class StoredSet(NamedTuple):
    manifest: Manifest
    rebuilt: RebuiltSet
    results: Sequence[StoredResult]
    problems: Sequence[str]


class Checked(NamedTuple):
    sets: Sequence[StoredSet]
    problems: Sequence[str]


def _check_each(
    check: Callable[[Path], CheckedT], paths: Iterable[Path]
) -> tuple[list[CheckedT], list[str]]:
    checked, problems = [], []
    for path in paths:
        try:
            checked.append(check(path))
        except ResultError as error:
            problems.append(str(error))
    return checked, problems


def _origin_of(path: Path, meta: Meta | None, fingerprint: str) -> Meta:
    if meta is None or meta.set is None:
        raise ResultError(f"{path} does not say which set it was made on")
    if meta.set != fingerprint:
        raise ResultError(
            f"{path} was made on the set {shortened(meta.set)}, and the set built "
            f"from its manifest is {shortened(fingerprint)}"
        )
    return meta


def _check_answers(rebuilt: RebuiltSet, fingerprint: str, path: Path) -> StoredResult:
    scored = read_stored(path, rebuilt.score)
    origin = _origin_of(path, scored.meta, fingerprint)
    if scored.not_in_the_set:
        answers = counted(len(scored.not_in_the_set), "answer", "answers")
        raise ResultError(f"{path} has {answers} to cases that are not in its set")
    return StoredResult(path, origin, scored.cells)


def _stale(manifest_file: Path, manifest: Manifest, fingerprint: str) -> list[str]:
    if manifest.fingerprint == fingerprint:
        return []
    return [
        f"{manifest_file} is for the set {shortened(manifest.fingerprint)}, and the "
        f"set built from it is {shortened(fingerprint)}. The generator has changed, or "
        "the file was edited"
    ]


def _check_set(directory: Path) -> StoredSet:
    manifest_file = directory / MANIFEST
    manifest = read_stored(manifest_file, Manifest.model_validate_json)
    rebuilt = build_again(manifest)
    fingerprint = fingerprint_of(rebuilt)
    results, problems = _check_each(
        partial(_check_answers, rebuilt, fingerprint), answers_in(directory)
    )
    stale = _stale(manifest_file, manifest, fingerprint)
    return StoredSet(manifest, rebuilt, results, [*stale, *problems])


def check_results(directory: Path) -> Checked:
    """Goes through everything, so one bad file does not hide the next."""
    sets, unreadable = _check_each(_check_set, sets_in(directory))
    problems = [problem for each in sets for problem in each.problems]
    return Checked(sets, [*unreadable, *problems])

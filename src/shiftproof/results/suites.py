"""Builds the set of a stored result again and scores answers with its key."""

from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple, Protocol

from shiftproof.case_set import Manifest, Suite, set_fingerprint
from shiftproof.cases.build import Case, build_cases
from shiftproof.cover.answers import read_decisions
from shiftproof.cover.build import CoverCase, build_covers
from shiftproof.cover.summary import CoverReport, score_covers
from shiftproof.scoring.answers import Meta, read_predictions
from shiftproof.scoring.matching import UnknownCase
from shiftproof.scoring.summary import ScoreReport, score_runs
from shiftproof.set_files import write_case_files, write_cover_files


class Report(Protocol):
    @property
    def meta(self) -> Meta | None: ...

    @property
    def not_in_the_key(self) -> Sequence[UnknownCase]: ...


class RebuiltSet(Protocol):
    def write_to(self, directory: Path) -> Path: ...

    def score(self, document: bytes) -> Report: ...


class RebuiltCases(NamedTuple):
    cases: tuple[Case, ...]

    def write_to(self, directory: Path) -> Path:
        return write_case_files(self.cases, directory)

    def score(self, document: bytes) -> ScoreReport:
        return score_runs(self.cases, read_predictions(document))


class RebuiltCovers(NamedTuple):
    cases: tuple[CoverCase, ...]

    def write_to(self, directory: Path) -> Path:
        return write_cover_files(self.cases, directory)

    def score(self, document: bytes) -> CoverReport:
        key = [case.key for case in self.cases]
        return score_covers(key, read_decisions(document))


_BUILDERS: dict[Suite, Callable[[int, int], RebuiltSet]] = {
    Suite.A: lambda seed, copies: RebuiltCases(build_cases(seed, copies)),
    Suite.B: lambda seed, copies: RebuiltCovers(build_covers(seed, copies)),
}


def build_again(manifest: Manifest) -> RebuiltSet:
    return _BUILDERS[manifest.suite](manifest.seed, manifest.copies)


def fingerprint_of(rebuilt: RebuiltSet) -> str:
    with TemporaryDirectory() as directory:
        return set_fingerprint(rebuilt.write_to(Path(directory)))

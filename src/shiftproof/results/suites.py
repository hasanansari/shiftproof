"""Builds the set of a stored result again and scores answers with its key."""

from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple, Protocol

from shiftproof.case_set import Manifest, Suite, set_fingerprint
from shiftproof.cases.build import Case, build_cases
from shiftproof.cover.answers import read_decisions
from shiftproof.cover.build import CoverCase, build_covers
from shiftproof.cover.compare import compare_cover_methods
from shiftproof.cover.key import CoverKeyEntry
from shiftproof.cover.methods import MethodKind
from shiftproof.cover.summary import score_covers
from shiftproof.results.rows import (
    CLAIM_COLUMNS,
    COVER_COLUMNS,
    ROSTER_COLUMNS,
    Row,
    claim_cells,
    cover_cells,
    method_row,
    roster_cells,
)
from shiftproof.roster.answers import read_rosters
from shiftproof.roster.build import build_rosters
from shiftproof.roster.compare import compare_roster_methods
from shiftproof.roster.key import RosterCase
from shiftproof.roster.summary import score_rosters
from shiftproof.scoring.answers import Meta, read_predictions
from shiftproof.scoring.compare import compare_methods
from shiftproof.scoring.matching import UnknownCase
from shiftproof.scoring.summary import score_runs
from shiftproof.set_files import (
    write_case_files,
    write_cover_files,
    write_roster_files,
)


class Scored(NamedTuple):
    meta: Meta | None
    not_in_the_set: Sequence[UnknownCase]
    cells: tuple[str, ...]


class RebuiltSet(Protocol):
    @property
    def cases(self) -> Sequence[object]: ...

    @property
    def columns(self) -> tuple[str, ...]: ...

    def write_to(self, directory: Path) -> Path: ...

    def score(self, document: bytes) -> Scored: ...

    def methods(self) -> list[Row]:
        """The baselines and the probes, which need no model."""


class RebuiltCases(NamedTuple):
    cases: tuple[Case, ...]
    columns: tuple[str, ...] = CLAIM_COLUMNS

    def write_to(self, directory: Path) -> Path:
        return write_case_files(self.cases, directory)

    def score(self, document: bytes) -> Scored:
        report = score_runs(self.cases, read_predictions(document))
        cells = claim_cells(report.all_runs, report.usage)
        return Scored(report.meta, report.not_in_the_key, cells)

    def methods(self) -> list[Row]:
        comparison = compare_methods(self.cases, [case.rota for case in self.cases])
        return [
            method_row(
                each.name,
                MethodKind.PROBE if each.is_probe else MethodKind.BASELINE,
                each.runs,
                claim_cells(each.scores),
            )
            for each in comparison.methods
        ]


class RebuiltCovers(NamedTuple):
    cases: tuple[CoverCase, ...]
    columns: tuple[str, ...] = COVER_COLUMNS

    def key(self) -> list[CoverKeyEntry]:
        return [case.key for case in self.cases]

    def write_to(self, directory: Path) -> Path:
        return write_cover_files(self.cases, directory)

    def score(self, document: bytes) -> Scored:
        report = score_covers(self.key(), read_decisions(document))
        cells = cover_cells(report.all_runs, report.repairs, report.usage)
        return Scored(report.meta, report.not_in_the_key, cells)

    def methods(self) -> list[Row]:
        situations = [case.situation for case in self.cases]
        comparison = compare_cover_methods(self.key(), situations)
        return [
            method_row(each.name, each.kind, each.runs, cover_cells(each.scores))
            for each in comparison.methods
        ]


class RebuiltRosters(NamedTuple):
    cases: tuple[RosterCase, ...]
    columns: tuple[str, ...] = ROSTER_COLUMNS

    def write_to(self, directory: Path) -> Path:
        return write_roster_files(self.cases, directory)

    def score(self, document: bytes) -> Scored:
        report = score_rosters(self.cases, read_rosters(document))
        cells = roster_cells(report.all_runs.total, report.repairs, report.usage)
        return Scored(report.meta, report.not_in_the_key, cells)

    def methods(self) -> list[Row]:
        comparison = compare_roster_methods(self.cases)
        return [
            method_row(each.name, each.kind, each.runs, roster_cells(each.scores.total))
            for each in comparison.methods
        ]


_BUILDERS: dict[Suite, Callable[[int, int], RebuiltSet]] = {
    Suite.A: lambda seed, copies: RebuiltCases(build_cases(seed, copies)),
    Suite.B: lambda seed, copies: RebuiltCovers(build_covers(seed, copies)),
    Suite.C: lambda seed, copies: RebuiltRosters(build_rosters(seed, copies)),
}


def build_again(manifest: Manifest) -> RebuiltSet:
    return _BUILDERS[manifest.suite](manifest.seed, manifest.copies)


def fingerprint_of(rebuilt: RebuiltSet) -> str:
    with TemporaryDirectory() as directory:
        return set_fingerprint(rebuilt.write_to(Path(directory)))

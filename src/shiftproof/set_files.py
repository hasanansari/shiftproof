"""Writes the files of a set. An agent may see only the directory that is returned."""

from collections.abc import Mapping, Sequence
from pathlib import Path

from shiftproof.cases.build import Case
from shiftproof.cover.build import CoverCase
from shiftproof.cover_report import render_cover_key, render_situation
from shiftproof.report import render_key, render_rota
from shiftproof.roster.key import RosterCase
from shiftproof.roster_report import render_brief, render_roster_key


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_set(shown: Path, cases: Mapping[str, str], key: str) -> Path:
    shown.mkdir(parents=True)
    for case_id, text in cases.items():
        _write(shown / f"{case_id}.json", text)
    _write(shown.with_name("key.json"), key)
    return shown


def write_case_files(cases: Sequence[Case], directory: Path) -> Path:
    rotas = {case.id: render_rota(case.rota) for case in cases}
    return _write_set(directory / "rotas", rotas, render_key(cases))


def write_cover_files(cases: Sequence[CoverCase], directory: Path) -> Path:
    situations = {case.key.id: render_situation(case.situation) for case in cases}
    return _write_set(directory / "cases", situations, render_cover_key(cases))


def write_roster_files(cases: Sequence[RosterCase], directory: Path) -> Path:
    briefs = {case.id: render_brief(case.brief) for case in cases}
    return _write_set(directory / "cases", briefs, render_roster_key(cases))

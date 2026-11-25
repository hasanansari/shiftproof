"""The commands of Suite C, in which a week of open slots gets its employees."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.case_set import MANIFEST, Suite, case_files
from shiftproof.command_io import (
    OutputFormat,
    prices_from,
    read_input,
    refuse,
    require_same_set,
    require_token_counts,
    require_unused,
    verified_fingerprint,
    write_manifest,
)
from shiftproof.command_options import (
    AnswersFile,
    Format,
    KeyFile,
    NewDirectory,
    PriceIn,
    PriceOut,
)
from shiftproof.report_lines import render_as_json
from shiftproof.roster.answers import read_rosters
from shiftproof.roster.brief import Brief
from shiftproof.roster.build import build_rosters
from shiftproof.roster.compare import compare_roster_methods
from shiftproof.roster.key import RosterCase, RosterKeyEntry, read_roster_key
from shiftproof.roster.summary import score_rosters
from shiftproof.roster_report import (
    render_roster_comparison,
    render_roster_scores,
    summarise_rosters,
)
from shiftproof.set_files import write_roster_files

roster_app = typer.Typer(help="Fill the open slots of a week lawfully.")

_SCORE_RENDERERS = {
    OutputFormat.TEXT: render_roster_scores,
    OutputFormat.JSON: render_as_json,
}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_roster_comparison,
    OutputFormat.JSON: render_as_json,
}


@roster_app.command("build")
def build(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each band. A copy has 3 cases.")
    ],
    out: NewDirectory,
) -> None:
    """Write weeks of open slots, and one lawful answer to each in a file apart.

    Show an agent only what is in cases/. Exits 2 if the directory is in use.
    """
    try:
        require_unused(out)
        cases = build_rosters(seed, copies)
        shown = write_roster_files(cases, out)
        write_manifest(shown, Suite.C, seed, copies)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_rosters(cases), nl=False)


def _sizes_in(briefs: Sequence[Brief]) -> list[tuple[str, int, int]]:
    return sorted((each.id, len(each.employees), len(each.slots)) for each in briefs)


def _sizes_said(key: Sequence[RosterKeyEntry]) -> list[tuple[str, int, int]]:
    return sorted((entry.id, entry.employees, entry.slots) for entry in key)


def _read_cases(key_file: Path) -> list[RosterCase]:
    """The key has no times and no ages, so the briefs next to it are needed too."""
    key = read_input(key_file, read_roster_key)
    files = case_files(key_file.with_name("cases"))
    briefs = [read_input(path, Brief.model_validate_json) for path in files]
    if _sizes_in(briefs) != _sizes_said(key):
        refuse(f"the cases in {key_file.parent} are not the ones in its key")
    by_id = {brief.id: brief for brief in briefs}
    return [RosterCase(by_id[entry.id], entry) for entry in key]


def _require_unchanged_cases(key_file: Path) -> None:
    if key_file.with_name(MANIFEST).exists():
        verified_fingerprint(key_file.with_name("cases"))


@roster_app.command("score")
def score(
    key_file: KeyFile,
    answers_file: AnswersFile,
    output_format: Format = OutputFormat.TEXT,
    price_in: PriceIn = None,
    price_out: PriceOut = None,
) -> None:
    """Judge an agent's rosters with the checker, and count the slots they fill.

    Reads the cases next to the key. Exits 0 however poor the score is, and 2 if a file
    cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    cases = _read_cases(key_file)
    predictions = read_input(answers_file, read_rosters)
    require_token_counts(answers_file, predictions.tokens, prices)
    require_same_set(predictions.meta, key_file)
    _require_unchanged_cases(key_file)
    report = score_rosters(cases, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


@roster_app.command("baselines")
def show_baselines(
    directory: Annotated[Path, typer.Argument(metavar="DIR")],
    output_format: Format = OutputFormat.TEXT,
) -> None:
    """Score methods that need no model on a set written by the build command.

    Exits 2 if the set cannot be read or its cases do not match its key.
    """
    comparison = compare_roster_methods(_read_cases(directory / "key.json"))
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)

"""The commands for the answers of real runs that are kept in the repository."""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.case_set import MANIFEST, Manifest, Suite
from shiftproof.command_io import (
    ExitCode,
    read_input,
    refuse,
    refuse_unknown_set,
    require_same_set,
    write,
)
from shiftproof.cover.answers import read_decisions
from shiftproof.results.check import Checked, StoredSet, check_results
from shiftproof.results.store import ResultError, add, place_for
from shiftproof.results.suites import UnsupportedSuiteError, require_supported
from shiftproof.results.table import put_into, render_results
from shiftproof.scoring.answers import Meta, read_predictions
from shiftproof.scoring.sides import HasMeta
from shiftproof.wording import counted

results_app = typer.Typer(help="Keep the answers of real runs and score them again.")

_READERS: dict[Suite, Callable[[bytes], HasMeta]] = {
    Suite.A: read_predictions,
    Suite.B: read_decisions,
}

ResultsDirectory = Annotated[
    Path, typer.Option("--results-dir", help="Where the results are kept.")
]
_DEFAULT_DIRECTORY = Path("results")
README = Path("README.md")


def _origin_of(answers_file: Path, suite: Suite) -> Meta:
    meta = read_input(answers_file, _READERS[suite]).meta
    if meta is None or meta.set is None:
        refuse_unknown_set(answers_file)
    return meta


@results_app.command("add")
def add_result(
    set_directory: Annotated[Path, typer.Argument(metavar="SET_DIR")],
    answers_file: Annotated[Path, typer.Argument(metavar="ANSWERS")],
    results: ResultsDirectory = _DEFAULT_DIRECTORY,
) -> None:
    """Keep the answers of a run, with the manifest of the set they were made on.

    Takes a set of Suite A or B. Exits 2 if the answers were made on another set, or if
    there is a result of the same name.
    """
    manifest_file = set_directory / MANIFEST
    manifest = read_input(manifest_file, Manifest.model_validate_json)
    try:
        require_supported(manifest.suite)
        origin = _origin_of(answers_file, manifest.suite)
        require_same_set(origin, set_directory / "key.json")
        place = place_for(results, manifest, origin)
        add(manifest_file, answers_file, place)
    except (ResultError, UnsupportedSuiteError) as error:
        refuse(str(error))
    except OSError as error:
        refuse(f"cannot write {error.filename}: {error.strerror}")
    typer.echo(place)


def _what_holds(sets: Sequence[StoredSet]) -> str:
    if not sets:
        return "no results to verify"
    results = sum(len(each.results) for each in sets)
    return (
        f"{counted(results, 'result', 'results')} in "
        f"{counted(len(sets), 'set', 'sets')} verified"
    )


def _check(results: Path) -> Checked:
    try:
        return check_results(results)
    except UnsupportedSuiteError as error:
        refuse(str(error))
    except OSError as error:
        refuse(f"cannot read {error.filename}: {error.strerror}")


@results_app.command("verify")
def verify(results: ResultsDirectory = _DEFAULT_DIRECTORY) -> None:
    """Build every set again from its manifest and score every result again.

    Exits 1 if anything does not fit, with a line for each problem, and 2 if the
    directory cannot be read. This does not show that a model was really run.
    """
    checked = _check(results)
    typer.echo("\n".join(checked.problems) or _what_holds(checked.sets))
    if checked.problems:
        raise typer.Exit(ExitCode.NOT_VERIFIED)


def _write_into_readme(tables: str) -> None:
    readme = read_input(README, bytes.decode)
    try:
        write(put_into(readme, tables), README)
    except ResultError as error:
        refuse(f"cannot write {README}: {error}")
    typer.echo(f"wrote the tables to {README}")


@results_app.command("table")
def show_table(
    results: ResultsDirectory = _DEFAULT_DIRECTORY,
    write_readme: Annotated[
        bool,
        typer.Option("--write-readme", help="Put the tables into ./README.md instead."),
    ] = False,
) -> None:
    """Print a Markdown table for every set, with the baselines below the results.

    Exits 2 with the problems that verify finds, because a result that does not fit its
    set has no score.
    """
    checked = _check(results)
    if checked.problems:
        refuse("\n".join(checked.problems))
    tables = render_results(checked.sets)
    if write_readme:
        _write_into_readme(tables)
        return
    typer.echo(tables, nl=False)

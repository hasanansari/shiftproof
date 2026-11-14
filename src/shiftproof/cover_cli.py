"""The commands of Suite B, in which someone calls in sick and has to be replaced."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.command_io import (
    OutputFormat,
    is_in_use,
    prices_from,
    read_input,
    refuse,
    write,
)
from shiftproof.cover.answers import read_decisions
from shiftproof.cover.build import CoverCase, build_covers
from shiftproof.cover.compare import compare_cover_methods
from shiftproof.cover.key import CoverKeyEntry, read_cover_key
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import score_covers
from shiftproof.cover_report import (
    render_cover_comparison,
    render_cover_key,
    render_cover_scores,
    render_situation,
    summarise_covers,
)
from shiftproof.report_lines import render_as_json

cover_app = typer.Typer(help="Find lawful cover for the shift of a sick employee.")

_SCORE_RENDERERS = {
    OutputFormat.TEXT: render_cover_scores,
    OutputFormat.JSON: render_as_json,
}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_cover_comparison,
    OutputFormat.JSON: render_as_json,
}


def _write_covers(cases: Sequence[CoverCase], directory: Path) -> None:
    shown = directory / "cases"
    shown.mkdir(parents=True)
    for case in cases:
        write(render_situation(case.situation), shown / f"{case.key.id}.json")
    write(render_cover_key(cases), directory / "key.json")


@cover_app.command("build")
def build(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each kind. A copy has 4 cases.")
    ],
    out: Annotated[Path, typer.Option(help="Directory to write, new or empty.")],
) -> None:
    """Write sick calls with a known answer, and the answers in a file apart from them.

    Show an agent only what is in cases/. Exits 2 if the directory is in use.
    """
    try:
        if is_in_use(out):
            refuse(f"{out} is not empty")
        cases = build_covers(seed, copies)
        _write_covers(cases, out)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_covers(cases), nl=False)


@cover_app.command("score")
def score(
    key_file: Annotated[Path, typer.Argument(metavar="KEY")],
    answers_file: Annotated[Path, typer.Argument(metavar="ANSWERS")],
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
    price_in: Annotated[
        float | None, typer.Option(min=0, help="Your price for a million input tokens.")
    ] = None,
    price_out: Annotated[
        float | None, typer.Option(min=0, help="The same for output tokens.")
    ] = None,
) -> None:
    """Compare an agent's decisions with the key of a set of sick calls.

    Exits 0 however poor the score is, and 2 if a file cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    key = read_input(key_file, read_cover_key)
    predictions = read_input(answers_file, read_decisions)
    if prices and not predictions.tokens:
        refuse(f"{answers_file} has no token counts to price")
    report = score_covers(key, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


def _read_situations(directory: Path) -> list[Situation]:
    files = sorted((directory / "cases").glob("*.json"))
    return [read_input(path, Situation.model_validate_json) for path in files]


def _read_key_of(
    directory: Path, situations: Sequence[Situation]
) -> tuple[CoverKeyEntry, ...]:
    key = read_input(directory / "key.json", read_cover_key)
    if sorted(each.rota.id for each in situations) != sorted(each.id for each in key):
        refuse(f"the cases in {directory} are not the ones in its key")
    return key


@cover_app.command("baselines")
def show_baselines(
    directory: Annotated[Path, typer.Argument(metavar="DIR")],
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
) -> None:
    """Score methods that need no model on a set written by the build command.

    Exits 2 if the set cannot be read or its cases do not match its key.
    """
    situations = _read_situations(directory)
    key = _read_key_of(directory, situations)
    comparison = compare_cover_methods(key, situations)
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)

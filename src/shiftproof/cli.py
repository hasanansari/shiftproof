"""Command-line entry point."""

from datetime import datetime
from typing import Annotated

import typer

from shiftproof import __version__
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.render import render_config
from shiftproof.model import Jurisdiction
from shiftproof.rules.registry import registered_rules

app = typer.Typer(add_completion=False)


def _print_version_and_exit(requested: bool) -> None:
    if not requested:
        return
    typer.echo(f"shiftproof {__version__}")
    raise typer.Exit


@app.callback()
def handle_global_options(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_print_version_and_exit,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Deterministic, code-scored evals for LLM shift-scheduling agents."""


@app.command()
def info() -> None:
    """Show the version and the number of registered rules."""
    typer.echo(f"version: {__version__}")
    typer.echo(f"registered rules: {len(registered_rules())}")


@app.command("config")
def show_config(
    jurisdiction: Jurisdiction,
    as_of: Annotated[datetime, typer.Option("--as-of", formats=["%Y-%m-%d"])],
) -> None:
    """Show the parameters that apply in a jurisdiction on a date."""
    resolved = load_jurisdiction(jurisdiction, as_of.date())
    typer.echo(render_config(resolved), nl=False)

from datetime import datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import ValidationError

from shiftproof import __version__
from shiftproof.checker import CheckResult, check_rota
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.render import render_config
from shiftproof.config.resolve import NotConfiguredError
from shiftproof.model import Jurisdiction, Rota, Severity
from shiftproof.report import describe_invalid, render_json, render_text
from shiftproof.rules.registry import registered_rules

app = typer.Typer(add_completion=False)


class ExitCode(IntEnum):
    NO_VIOLATION = 0
    VIOLATION = 1
    NOT_JUDGED = 2


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


_RENDERERS = {OutputFormat.TEXT: render_text, OutputFormat.JSON: render_json}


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


def _refuse(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(ExitCode.NOT_JUDGED)


@app.command("config")
def show_config(
    jurisdiction: Jurisdiction,
    as_of: Annotated[datetime, typer.Option("--as-of", formats=["%Y-%m-%d"])],
) -> None:
    """Show the parameters that apply in a jurisdiction on a date."""
    try:
        resolved = load_jurisdiction(jurisdiction, as_of.date())
    except NotConfiguredError as error:
        _refuse(str(error))
    typer.echo(render_config(resolved), nl=False)


def _read_rota(path: Path) -> Rota:
    try:
        return Rota.model_validate_json(path.read_bytes())
    except OSError as error:
        _refuse(f"cannot read {path}: {error.strerror}")
    except ValidationError as error:
        _refuse(describe_invalid(error))
    except OverflowError as error:
        # Checking the period turns shift times into local dates, as judging does.
        _refuse(str(error))


def _judge(rota: Rota, as_of: datetime | None) -> CheckResult:
    try:
        return check_rota(rota, as_of.date() if as_of else None)
    except (NotConfiguredError, OverflowError) as error:
        # Dates at the edge of years 1 and 9999 validate, then overflow in arithmetic.
        _refuse(str(error))


def _exit_code(result: CheckResult) -> ExitCode:
    severities = {finding.severity for finding in result.findings}
    if Severity.VIOLATION in severities:
        return ExitCode.VIOLATION
    return ExitCode.NO_VIOLATION


@app.command()
def check(
    rota_file: Path,
    as_of: Annotated[
        datetime | None,
        typer.Option(
            "--as-of",
            formats=["%Y-%m-%d"],
            help="Date of the parameters. Default: the first business date.",
        ),
    ] = None,
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
) -> None:
    """Run every rule on a rota.

    Exits 0 without a violation, 1 with one, and 2 if the rota cannot be judged.
    """
    result = _judge(_read_rota(rota_file), as_of)
    typer.echo(_RENDERERS[output_format](result), nl=False)
    raise typer.Exit(_exit_code(result))

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Annotated, NoReturn, TypeVar

import typer
from pydantic import ValidationError

from shiftproof import __version__
from shiftproof.cases.build import Case, build_cases
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.key import KeyEntry
from shiftproof.cases.spec import RotaSpec
from shiftproof.checker import CheckResult, check_rota
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.render import render_config
from shiftproof.config.resolve import NotConfiguredError
from shiftproof.model import Jurisdiction, Rota, Severity
from shiftproof.report import (
    render_json,
    render_key,
    render_rota,
    render_text,
    summarise_cases,
)
from shiftproof.report_lines import render_as_json
from shiftproof.rules.registry import registered_rules
from shiftproof.score_report import render_comparison, render_scores
from shiftproof.scoring.answers import NoAnswersError, RulesMode, read_predictions
from shiftproof.scoring.compare import compare_methods
from shiftproof.scoring.key import read_key
from shiftproof.scoring.summary import score_runs
from shiftproof.scoring.usage import Prices
from shiftproof.wording import describe_invalid

app = typer.Typer(add_completion=False)


class ExitCode(IntEnum):
    NO_VIOLATION = 0
    VIOLATION = 1
    NOT_JUDGED = 2


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


# The Monday that the example rotas start on.
_DEFAULT_START = datetime.fromisoformat("2026-11-02")
_RENDERERS = {OutputFormat.TEXT: render_text, OutputFormat.JSON: render_json}
_SCORE_RENDERERS = {OutputFormat.TEXT: render_scores, OutputFormat.JSON: render_as_json}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_comparison,
    OutputFormat.JSON: render_as_json,
}
ParsedT = TypeVar("ParsedT")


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


def _write(text: str, out: Path | None) -> None:
    if out is None:
        typer.echo(text, nl=False)
        return
    try:
        out.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        _refuse(f"cannot write {out}: {error.strerror}")


# Typer reads the options from the parameters, so six options need six of them.
@app.command()
def generate(  # noqa: PLR0913
    *,
    seed: Annotated[int, typer.Option(help="The same seed gives the same rota.")],
    employees: Annotated[int, typer.Option(help="1 to 50.")],
    weeks: Annotated[int, typer.Option(help="1 to 12.")],
    young: Annotated[int, typer.Option(help="How many are 16 or 17.")] = 0,
    start: Annotated[
        datetime,
        typer.Option(formats=["%Y-%m-%d"], show_default="2026-11-02", help="A Monday."),
    ] = _DEFAULT_START,
    out: Annotated[
        Path | None, typer.Option(help="File to write. Default: standard output.")
    ] = None,
) -> None:
    """Write a rota that passes every rule, as JSON.

    Exits 2 if there is no rota with these options.
    """
    try:
        spec = RotaSpec(
            seed=seed,
            employees=employees,
            weeks=weeks,
            first_monday=start.date(),
            young_workers=young,
        )
        rota = generate_rota(spec)
    except ValidationError as error:
        _refuse(describe_invalid(error))
    except OverflowError as error:
        _refuse(str(error))
    _write(render_rota(rota), out)


def _is_in_use(directory: Path) -> bool:
    return directory.exists() and any(directory.iterdir())


def _write_cases(cases: Sequence[Case], directory: Path) -> None:
    rotas = directory / "rotas"
    rotas.mkdir(parents=True)
    for case in cases:
        _write(render_rota(case.rota), rotas / f"{case.id}.json")
    _write(render_key(cases), directory / "key.json")


@app.command("cases")
def write_cases(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each kind. A copy has 11 cases.")
    ],
    out: Annotated[Path, typer.Option(help="Directory to write, new or empty.")],
) -> None:
    """Write rotas with a known answer, and the answers in a file apart from them.

    Show an agent only what is in rotas/. Exits 2 if the directory is in use.
    """
    try:
        if _is_in_use(out):
            _refuse(f"{out} is not empty")
        cases = build_cases(seed, copies)
        _write_cases(cases, out)
    except OSError as error:
        _refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_cases(cases), nl=False)


def _read_input(path: Path, parse: Callable[[bytes], ParsedT]) -> ParsedT:
    # A command that reads several files has to say which one is wrong.
    try:
        return parse(path.read_bytes())
    except OSError as error:
        _refuse(f"cannot read {path}: {error.strerror}")
    except ValidationError as error:
        _refuse(f"{path} is not valid\n{describe_invalid(error)}")


def _prices(price_in: float | None, price_out: float | None) -> Prices | None:
    if price_in is None and price_out is None:
        return None
    if price_in is None or price_out is None:
        _refuse("--price-in and --price-out go together")
    return Prices(input=price_in, output=price_out)


def _read_rotas(cases_directory: Path) -> list[Rota]:
    files = sorted((cases_directory / "rotas").glob("*.json"))
    return [_read_input(path, Rota.model_validate_json) for path in files]


def _read_key_of(cases_directory: Path, rotas: Sequence[Rota]) -> tuple[KeyEntry, ...]:
    key = _read_input(cases_directory / "key.json", read_key)
    if sorted(rota.id for rota in rotas) != sorted(entry.id for entry in key):
        _refuse(f"the rotas in {cases_directory} are not the ones in its key")
    return key


@app.command()
def score(
    key_file: Annotated[Path, typer.Argument(metavar="KEY")],
    predictions_file: Annotated[Path, typer.Argument(metavar="PREDICTIONS")],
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
    """Compare an agent's claims with the key of a set of cases.

    Exits 0 however poor the score is, and 2 if a file cannot be read or used.
    """
    prices = _prices(price_in, price_out)
    key = _read_input(key_file, read_key)
    predictions = _read_input(predictions_file, read_predictions)
    if prices and not predictions.tokens:
        _refuse(f"{predictions_file} has no token counts to price")
    report = score_runs(key, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


@app.command("baselines")
def show_baselines(
    cases_directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
) -> None:
    """Score methods that know no rules on a set written by the cases command.

    Exits 2 if the set cannot be read or its rotas do not match its key.
    """
    rotas = _read_rotas(cases_directory)
    comparison = compare_methods(_read_key_of(cases_directory, rotas), rotas)
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)


def _read_rotas_to_ask(cases_directory: Path) -> list[Rota]:
    rotas = _read_rotas(cases_directory)
    if not rotas:
        _refuse(f"there are no rotas in {cases_directory / 'rotas'}")
    return rotas


@contextmanager
def _needing_inspect() -> Iterator[None]:
    try:
        yield
    except ModuleNotFoundError as error:
        _refuse(f"{error}. To install what this command needs: uv sync --extra eval")
    except NoAnswersError as error:
        _refuse(str(error))


# Six options again, as in generate.
@app.command("run")
def run_model(  # noqa: PLR0913
    cases_directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    *,
    model: Annotated[
        str, typer.Option(help="Goes to Inspect AI as it is, for example openai/NAME.")
    ],
    out: Annotated[Path, typer.Option(help="Directory to write, new or empty.")],
    epochs: Annotated[
        int, typer.Option(min=1, help="How often to ask about each rota.")
    ] = 1,
    rules: Annotated[
        RulesMode, typer.Option(help="Give the rules with their numbers, or by name.")
    ] = RulesMode.GIVEN,
    limit: Annotated[
        int | None, typer.Option(min=1, help="Ask about the first rotas only.")
    ] = None,
) -> None:
    """Ask a model for the violations in the rotas of a set, and score its answers.

    Exits 0 however poor the score is, and 2 if there are no answers to score.
    """
    with _needing_inspect():
        from shiftproof.runner.export import export_log, render_answers
        from shiftproof.runner.run import add_scores, ask
        from shiftproof.runner.task import suite_a

        if _is_in_use(out):
            _refuse(f"{out} is not empty")
        rotas = _read_rotas_to_ask(cases_directory)
        log = ask(suite_a(rotas, rules, limit), model, epochs, out / "logs")
        _write(render_answers(export_log(Path(log.location))), out / "answers.json")
        # Read only now, after the model has answered.
        key = _read_key_of(cases_directory, rotas)
        add_scores(log, key)
    predictions = _read_input(out / "answers.json", read_predictions)
    typer.echo(render_scores(score_runs(key, predictions)), nl=False)


@app.command("export")
def export_answers(
    log_file: Annotated[Path, typer.Argument(metavar="LOG")],
    *,
    out: Annotated[Path, typer.Option(help="File to write.")],
) -> None:
    """Write the answers in the log of an earlier run to a file that score can read.

    Exits 2 if the run did not finish or the log is not one of ours.
    """
    with _needing_inspect():
        from shiftproof.runner.export import export_log, render_answers

        _write(render_answers(export_log(log_file)), out)

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from shiftproof import __version__
from shiftproof.case_set import Suite, case_files
from shiftproof.cases.build import build_cases
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.key import KeyEntry
from shiftproof.cases.spec import RotaSpec
from shiftproof.checker import CheckResult, check_rota
from shiftproof.command_io import (
    ExitCode,
    OutputFormat,
    needing_inspect,
    prices_from,
    read_input,
    refuse,
    require_same_set,
    require_token_counts,
    require_unused,
    settings_for,
    verified_fingerprint,
    write,
    write_manifest,
)
from shiftproof.command_options import (
    AnswersDirectory,
    AssumedAnswer,
    DryRun,
    DryRunOptions,
    EarlierAnswers,
    FailIfWorse,
    Format,
    KeyFile,
    LogFile,
    MaxConnections,
    MaxTokens,
    ModelName,
    NewAnswers,
    NewDirectory,
    NewFile,
    PriceIn,
    PriceOut,
    ReasoningEffort,
    Rules,
    RunOptions,
    RunPriceIn,
    RunPriceOut,
    SamplingSeed,
    Temperature,
)
from shiftproof.compare_command import print_comparison, require_one_set
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.render import render_config
from shiftproof.config.resolve import NotConfiguredError
from shiftproof.cover_cli import cover_app
from shiftproof.dry_run_command import (
    FirstMessages,
    directory_for_answers,
    print_dry_run,
)
from shiftproof.model import Jurisdiction, Rota, Severity
from shiftproof.report import (
    render_json,
    render_rota,
    render_text,
    summarise_cases,
)
from shiftproof.report_lines import render_as_json
from shiftproof.results_cli import results_app
from shiftproof.roster_cli import roster_app
from shiftproof.rules.registry import registered_rules
from shiftproof.runner.prompt import PROMPT_VERSION, task_text
from shiftproof.score_report import render_comparison, render_scores
from shiftproof.scoring.answers import RulesMode, read_predictions
from shiftproof.scoring.compare import compare_methods
from shiftproof.scoring.key import read_key
from shiftproof.scoring.matching import first_by_id
from shiftproof.scoring.score import CaseScore
from shiftproof.scoring.sides import sides_of
from shiftproof.scoring.summary import score_runs, scored_runs
from shiftproof.set_files import write_case_files
from shiftproof.wording import describe_invalid

app = typer.Typer(add_completion=False)
app.add_typer(cover_app, name="cover")
app.add_typer(roster_app, name="roster")
app.add_typer(results_app, name="results")


# The Monday that the example rotas start on.
_DEFAULT_START = datetime.fromisoformat("2026-11-02")
_RENDERERS = {OutputFormat.TEXT: render_text, OutputFormat.JSON: render_json}
_SCORE_RENDERERS = {OutputFormat.TEXT: render_scores, OutputFormat.JSON: render_as_json}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_comparison,
    OutputFormat.JSON: render_as_json,
}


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
    """Deterministic, code-scored evals for language models that work on shift rotas."""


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
    try:
        resolved = load_jurisdiction(jurisdiction, as_of.date())
    except NotConfiguredError as error:
        refuse(str(error))
    typer.echo(render_config(resolved), nl=False)


def _read_rota(path: Path) -> Rota:
    try:
        return Rota.model_validate_json(path.read_bytes())
    except OSError as error:
        refuse(f"cannot read {path}: {error.strerror}")
    except ValidationError as error:
        refuse(describe_invalid(error))
    except OverflowError as error:
        # Checking the period turns shift times into local dates, as judging does.
        refuse(str(error))


def _judge(rota: Rota, as_of: datetime | None) -> CheckResult:
    try:
        return check_rota(rota, as_of.date() if as_of else None)
    except (NotConfiguredError, OverflowError) as error:
        # Dates at the edge of years 1 and 9999 validate, then overflow in arithmetic.
        refuse(str(error))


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
    output_format: Format = OutputFormat.TEXT,
) -> None:
    """Run every rule on a rota.

    Exits 0 without a violation, 1 with one, and 2 if the rota cannot be judged.
    """
    result = _judge(_read_rota(rota_file), as_of)
    typer.echo(_RENDERERS[output_format](result), nl=False)
    raise typer.Exit(_exit_code(result))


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
        refuse(describe_invalid(error))
    except OverflowError as error:
        refuse(str(error))
    write(render_rota(rota), out)


@app.command("cases")
def write_cases(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each kind. A copy has 11 cases.")
    ],
    out: NewDirectory,
) -> None:
    """Write rotas with a known answer, and the answers in a file apart from them.

    Show an agent only what is in rotas/. Exits 2 if the directory is in use.
    """
    try:
        require_unused(out)
        cases = build_cases(seed, copies)
        rotas = write_case_files(cases, out)
        write_manifest(rotas, Suite.A, seed, copies)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_cases(cases), nl=False)


def _read_rotas(cases_directory: Path) -> list[Rota]:
    files = case_files(cases_directory / "rotas")
    return [read_input(path, Rota.model_validate_json) for path in files]


def _read_key_of(cases_directory: Path, rotas: Sequence[Rota]) -> tuple[KeyEntry, ...]:
    key = read_input(cases_directory / "key.json", read_key)
    if sorted(rota.id for rota in rotas) != sorted(entry.id for entry in key):
        refuse(f"the rotas in {cases_directory} are not the ones in its key")
    return key


@app.command()
def score(
    key_file: KeyFile,
    predictions_file: Annotated[Path, typer.Argument(metavar="PREDICTIONS")],
    output_format: Format = OutputFormat.TEXT,
    price_in: PriceIn = None,
    price_out: PriceOut = None,
) -> None:
    """Compare an agent's claims with the key of a set of cases.

    Exits 0 however poor the score is, and 2 if a file cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    key = read_input(key_file, read_key)
    predictions = read_input(predictions_file, read_predictions)
    require_token_counts(predictions_file, predictions.tokens, prices)
    require_same_set(predictions.meta, key_file)
    report = score_runs(key, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


@app.command("compare")
def compare_runs(
    key_file: KeyFile,
    a_file: EarlierAnswers,
    b_file: NewAnswers,
    fail_if_worse: FailIfWorse = False,
) -> None:
    """Compare two answers files for the same set, case by case.

    A is the earlier run and B the new one. Exits 0 whatever the verdict is, unless
    --fail-if-worse is given, and 2 if the files cannot be compared.
    """
    key = read_input(key_file, read_key)
    a, b = (read_input(file, read_predictions) for file in (a_file, b_file))
    require_one_set(key_file, (a_file, a.meta), (b_file, b.meta))
    sides = sides_of(key, a, b, scored_runs, CaseScore.is_exact)
    print_comparison(sides, "exact answers", fail_if_worse)


@app.command("baselines")
def show_baselines(
    cases_directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    output_format: Format = OutputFormat.TEXT,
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
        refuse(f"there are no rotas in {cases_directory / 'rotas'}")
    return rotas


def _first_messages(cases_directory: Path, options: RunOptions) -> FirstMessages:
    rotas = _read_rotas_to_ask(cases_directory)
    verified_fingerprint(cases_directory / "rotas")
    asked = first_by_id(rotas, options.limit)
    texts = [task_text(rota, options.rules) for rota in asked]
    return FirstMessages(Suite.A, PROMPT_VERSION, texts)


def _ask(cases_directory: Path, out: Path, options: RunOptions) -> None:
    with needing_inspect():
        from shiftproof.runner.export import export_log
        from shiftproof.runner.run import add_scores, with_settings, write_answers
        from shiftproof.runner.scorer import exact_match
        from shiftproof.runner.task import suite_a

        require_unused(out)
        rotas = _read_rotas_to_ask(cases_directory)
        fingerprint = verified_fingerprint(cases_directory / "rotas")
        task = suite_a(rotas, options.rules, fingerprint, options.limit)
        task = with_settings(task, options.settings, options.max_connections)
        log = write_answers(task, options.model, options.epochs, out, export_log)
        # Read only now, after the model has answered.
        key = _read_key_of(cases_directory, rotas)
        add_scores(log, exact_match(key))
    predictions = read_input(out / "answers.json", read_predictions)
    typer.echo(render_scores(score_runs(key, predictions)), nl=False)


# Many options again, as in generate.
@app.command("run")
def run_model(  # noqa: PLR0913
    cases_directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    *,
    model: ModelName,
    out: AnswersDirectory = None,
    epochs: Annotated[
        int, typer.Option(min=1, help="How often to ask about each rota.")
    ] = 1,
    rules: Rules = RulesMode.GIVEN,
    limit: Annotated[
        int | None, typer.Option(min=1, help="Ask about the first rotas only.")
    ] = None,
    max_tokens: MaxTokens = None,
    reasoning_effort: ReasoningEffort = None,
    temperature: Temperature = None,
    sampling_seed: SamplingSeed = None,
    max_connections: MaxConnections = None,
    dry_run: DryRun = False,
    price_in: RunPriceIn = None,
    price_out: RunPriceOut = None,
    assume_answer_tokens: AssumedAnswer = None,
) -> None:
    """Ask a model for the violations in the rotas of a set, and score its answers.

    Exits 0 however poor the score is, and 2 if there are no answers to score.
    """
    settings = settings_for(
        epochs, max_tokens, reasoning_effort, temperature, sampling_seed
    )
    options = RunOptions(model, epochs, rules, limit, settings, max_connections)
    for_dry_run = DryRunOptions(price_in, price_out, assume_answer_tokens)
    if dry_run:
        messages = _first_messages(cases_directory, options)
        print_dry_run(messages, options, for_dry_run)
        return
    _ask(cases_directory, directory_for_answers(out, for_dry_run), options)


@app.command("export")
def export_answers(
    log_file: LogFile,
    *,
    out: NewFile,
) -> None:
    """Write the answers in the log of an earlier run to a file that score can read.

    Exits 2 if the run did not finish or the log is not one of ours.
    """
    with needing_inspect():
        from shiftproof.runner.export import export_log, render_answers

        write(render_answers(export_log(log_file)), out)

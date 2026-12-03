"""The commands of Suite B, in which someone calls in sick and has to be replaced."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.case_set import Suite, case_files
from shiftproof.command_io import (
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
    AnswersFile,
    AssumedAnswer,
    AssumedFeedback,
    DryRun,
    DryRunOptions,
    EarlierAnswers,
    FailIfWorse,
    FirstAttempt,
    FirstCases,
    Format,
    KeyFile,
    LogFile,
    MaxConnections,
    MaxTokens,
    ModelName,
    MostAttempts,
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
from shiftproof.compare_command import (
    level_of,
    print_comparison,
    read_attempts_to_compare,
)
from shiftproof.cover.answers import read_decision, read_decisions
from shiftproof.cover.build import build_covers
from shiftproof.cover.compare import compare_cover_methods
from shiftproof.cover.key import CoverKeyEntry, read_cover_key
from shiftproof.cover.score import CoverScore
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import score_covers, scored_covers
from shiftproof.cover_report import (
    render_cover_comparison,
    render_cover_scores,
    summarise_covers,
)
from shiftproof.dry_run_command import (
    FirstMessages,
    directory_for_answers,
    print_dry_run,
)
from shiftproof.report_lines import render_as_json
from shiftproof.runner.cover_prompt import PROMPT_VERSION, task_text
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.matching import first_by_id
from shiftproof.scoring.sides import sides_of
from shiftproof.set_files import write_cover_files

cover_app = typer.Typer(help="Find lawful cover for the shift of a sick employee.")

_SCORE_RENDERERS = {
    OutputFormat.TEXT: render_cover_scores,
    OutputFormat.JSON: render_as_json,
}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_cover_comparison,
    OutputFormat.JSON: render_as_json,
}


@cover_app.command("build")
def build(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each kind. A copy has 4 cases.")
    ],
    out: NewDirectory,
) -> None:
    """Write sick calls with a known answer, and the answers in a file apart from them.

    Show an agent only what is in cases/. Exits 2 if the directory is in use.
    """
    try:
        require_unused(out)
        cases = build_covers(seed, copies)
        shown = write_cover_files(cases, out)
        write_manifest(shown, Suite.B, seed, copies)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_covers(cases), nl=False)


@cover_app.command("score")
def score(
    key_file: KeyFile,
    answers_file: AnswersFile,
    output_format: Format = OutputFormat.TEXT,
    price_in: PriceIn = None,
    price_out: PriceOut = None,
) -> None:
    """Compare an agent's decisions with the key of a set of sick calls.

    Exits 0 however poor the score is, and 2 if a file cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    key = read_input(key_file, read_cover_key)
    predictions = read_input(answers_file, read_decisions)
    require_token_counts(answers_file, predictions.tokens, prices)
    require_same_set(predictions.meta, key_file)
    report = score_covers(key, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


@cover_app.command("compare")
def compare_runs(
    key_file: KeyFile,
    a_file: EarlierAnswers,
    b_file: NewAnswers,
    first_attempt: FirstAttempt = False,
    fail_if_worse: FailIfWorse = False,
) -> None:
    """Compare two answers files for the same set, case by case.

    Takes the final attempt at each case. A is the earlier run and B the new one. Exits
    0 whatever the verdict is, unless --fail-if-worse is given, and 2 if the files
    cannot be compared.
    """
    key = read_input(key_file, read_cover_key)
    a, b = read_attempts_to_compare(
        key_file, (a_file, b_file), read_decision, first_attempt
    )
    sides = sides_of(key, a, b, scored_covers, CoverScore.passes)
    print_comparison(sides, level_of(first_attempt), fail_if_worse)


def _read_situations(directory: Path) -> list[Situation]:
    files = case_files(directory / "cases")
    return [read_input(path, Situation.model_validate_json) for path in files]


def _read_key_of(
    directory: Path, situations: Sequence[Situation]
) -> tuple[CoverKeyEntry, ...]:
    key = read_input(directory / "key.json", read_cover_key)
    if sorted(each.id for each in situations) != sorted(each.id for each in key):
        refuse(f"the cases in {directory} are not the ones in its key")
    return key


@cover_app.command("baselines")
def show_baselines(
    directory: Annotated[Path, typer.Argument(metavar="DIR")],
    output_format: Format = OutputFormat.TEXT,
) -> None:
    """Score methods that need no model on a set written by the build command.

    Exits 2 if the set cannot be read or its cases do not match its key.
    """
    situations = _read_situations(directory)
    key = _read_key_of(directory, situations)
    comparison = compare_cover_methods(key, situations)
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)


def _read_situations_to_ask(directory: Path) -> list[Situation]:
    situations = _read_situations(directory)
    if not situations:
        refuse(f"there are no cases in {directory / 'cases'}")
    return situations


def _first_messages(directory: Path, options: RunOptions) -> FirstMessages:
    situations = _read_situations_to_ask(directory)
    verified_fingerprint(directory / "cases")
    asked = first_by_id(situations, options.limit)
    texts = [task_text(situation, options.rules) for situation in asked]
    return FirstMessages(Suite.B, PROMPT_VERSION, texts)


def _ask(directory: Path, out: Path, options: RunOptions, attempts: int) -> None:
    with needing_inspect():
        from shiftproof.runner.cover_task import export_cover_log, suite_b
        from shiftproof.runner.run import add_scores, with_settings, write_answers
        from shiftproof.runner.scorer import lawful_cover

        require_unused(out)
        situations = _read_situations_to_ask(directory)
        fingerprint = verified_fingerprint(directory / "cases")
        task = suite_b(situations, options.rules, attempts, fingerprint, options.limit)
        task = with_settings(task, options.settings, options.max_connections)
        log = write_answers(task, options.model, options.epochs, out, export_cover_log)
        # Read only now, after the model has answered.
        key = _read_key_of(directory, situations)
        add_scores(log, lawful_cover(key))
    predictions = read_input(out / "answers.json", read_decisions)
    typer.echo(render_cover_scores(score_covers(key, predictions)), nl=False)


# Typer reads the options from the parameters, so each option needs one.
@cover_app.command("run")
def run_model(  # noqa: PLR0913
    directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    *,
    model: ModelName,
    out: AnswersDirectory = None,
    epochs: Annotated[
        int, typer.Option(min=1, help="How often to ask about each sick call.")
    ] = 1,
    rules: Rules = RulesMode.GIVEN,
    attempts: MostAttempts = 3,
    limit: FirstCases = None,
    max_tokens: MaxTokens = None,
    reasoning_effort: ReasoningEffort = None,
    temperature: Temperature = None,
    sampling_seed: SamplingSeed = None,
    max_connections: MaxConnections = None,
    dry_run: DryRun = False,
    price_in: RunPriceIn = None,
    price_out: RunPriceOut = None,
    assume_answer_tokens: AssumedAnswer = None,
    assume_feedback_tokens: AssumedFeedback = None,
) -> None:
    """Ask a model to cover the sick calls of a set, and score its answers.

    An answer that fails the checks is sent back with what they found. Exits 0 however
    poor the score is, and 2 if there are no answers to score.
    """
    settings = settings_for(
        epochs, max_tokens, reasoning_effort, temperature, sampling_seed
    )
    options = RunOptions(model, epochs, rules, limit, settings, max_connections)
    for_dry_run = DryRunOptions(
        price_in, price_out, assume_answer_tokens, assume_feedback_tokens
    )
    if dry_run:
        messages = _first_messages(directory, options)
        print_dry_run(messages, options, for_dry_run, attempts)
        return
    _ask(directory, directory_for_answers(out, for_dry_run), options, attempts)


@cover_app.command("export")
def export_answers(
    log_file: LogFile,
    *,
    out: NewFile,
) -> None:
    """Write the answers in the log of an earlier run to a file that score can read.

    Exits 2 if the run did not finish or the log is not one of ours.
    """
    with needing_inspect():
        from shiftproof.runner.cover_task import export_cover_log
        from shiftproof.runner.export import render_answers

        write(render_answers(export_cover_log(log_file)), out)
